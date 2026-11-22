#!/usr/bin/env python3
"""MCP LinkedIn · publicación de posts en el perfil y estadísticas (Posts API /rest).

Credenciales: LINKEDIN_CLIENT_ID y LINKEDIN_CLIENT_SECRET (.env.mac) y el token del
usuario en ``datos/subacuatico/credenciales/linkedin.json`` (lo crea
``servers/linkedin_autorizar.py``, scopes openid, profile, w_member_social). El
access token dura ~60 días; si LinkedIn da refresh token, se renueva solo.

LinkedIn no programa por API en el plan estándar: ``li_programar`` deja el post en
una cola local y un hilo lo publica a su hora. En modo privado la cola retiene la
publicación hasta pasar a modo público.

Gobierno recomendado en CWP:
  read      li_cuenta, li_posts, li_cola
  external  li_programar, li_reprogramar, li_cancelar
"""
from __future__ import annotations

import json
import mimetypes
import os
import sys
from datetime import timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import httpx
from mcp.server.fastmcp import FastMCP
from shared import subacuatico as S
from shared.tenant_ctx import tenant_tool

mcp = FastMCP("LinkedIn", host=os.getenv("MCP_HOST", "0.0.0.0"), port=int(os.getenv("MCP_LINKEDIN_PORT", "8132")))

API = "https://api.linkedin.com"
_TRANSPORT: httpx.BaseTransport | None = None
LIMITE_TEXTO = 3000


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _token() -> str:
    c = S.cargar_cred("linkedin")
    if not c.get("access_token"):
        raise RuntimeError("LinkedIn no está autorizado: ejecuta «./cwp-mac.sh linkedin-autorizar» (ver 07-implantacion).")
    from datetime import datetime

    if c.get("expira") and datetime.fromisoformat(c["expira"]) - S.ahora_utc() < timedelta(minutes=30):
        if not c.get("refresh_token"):
            raise RuntimeError("El token de LinkedIn ha caducado y no hay refresh token: repite linkedin-autorizar.")
        r = httpx.post(f"{API}/oauth/v2/accessToken",
                       data={"grant_type": "refresh_token", "refresh_token": c["refresh_token"],
                             "client_id": os.getenv("LINKEDIN_CLIENT_ID", ""),
                             "client_secret": os.getenv("LINKEDIN_CLIENT_SECRET", "")},
                       timeout=30, transport=_TRANSPORT)
        r.raise_for_status()
        d = r.json()
        if "access_token" not in d:
            raise RuntimeError(f"LinkedIn no renovó el token: {d}")
        c.update(access_token=d["access_token"], refresh_token=d.get("refresh_token", c["refresh_token"]),
                 expira=(S.ahora_utc() + timedelta(seconds=int(d.get("expires_in", 5184000)))).isoformat())
        S.guardar_cred("linkedin", c)
    return c["access_token"]


def _api(method: str, path: str, *, body: dict[str, Any] | None = None, params: dict | None = None,
         content: bytes | None = None, ctype: str = "") -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {_token()}", "LinkedIn-Version": "202501",
               "X-Restli-Protocol-Version": "2.0.0"}
    if ctype:
        headers["Content-Type"] = ctype
    with httpx.Client(timeout=60, transport=_TRANSPORT) as h:
        r = h.request(method, f"{API}{path}", json=body, params=params, content=content, headers=headers)
    d = r.json() if r.content and r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code >= 400:
        raise RuntimeError(f"LinkedIn: {r.status_code} · {d.get('message') or r.text[:300]}")
    if r.status_code == 201 and not d:
        d = {"id": r.headers.get("x-restli-id") or r.headers.get("linkedin-id") or ""}
    return d


def _yo() -> dict[str, Any]:
    """Perfil (OpenID userinfo): sub es el id de persona para el URN."""
    return _api("GET", "/v2/userinfo")


def _urn_persona() -> str:
    sub = _yo().get("sub")
    if not sub:
        raise RuntimeError("LinkedIn no devolvió el id de persona (scope openid).")
    return f"urn:li:person:{sub}"


def _subir_imagen(urn: str, ruta: Path) -> str:
    """initializeUpload + PUT binario → URN de imagen para el post."""
    d = _api("POST", "/rest/images?action=initializeUpload", body={"initializeUploadRequest": {"owner": urn}})
    up = (d.get("value") or {})
    url, urn_img = up.get("uploadUrl"), up.get("image")
    if not url or not urn_img:
        raise RuntimeError(f"LinkedIn no aceptó la imagen: {d}")
    tipo = mimetypes.guess_type(ruta.name)[0] or "image/jpeg"
    _api("PUT", url.replace(API, ""), content=ruta.read_bytes(), ctype=tipo)
    return urn_img


def publicar(datos: dict[str, Any]) -> dict[str, Any]:
    urn = _urn_persona()
    body: dict[str, Any] = {
        "author": urn, "commentary": datos["texto"], "visibility": "PUBLIC",
        "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
        "lifecycleState": "PUBLISHED", "isReshareDisabledByAuthor": False,
    }
    if datos.get("ruta_imagen"):
        urn_img = _subir_imagen(urn, Path(datos["ruta_imagen"]))
        body["content"] = {"media": {"id": urn_img}}
    elif datos.get("enlace"):
        body["content"] = {"article": {"source": datos["enlace"], "title": datos.get("titulo_enlace") or datos["enlace"]}}
    d = _api("POST", "/rest/posts", body=body)
    pid = d.get("id") or ""
    return {"id": pid, "url": f"https://www.linkedin.com/feed/update/{pid}" if pid else ""}


COLA = S.Cola("linkedin", publicar)


@mcp.tool(name="li_cuenta")
@tenant_tool
def li_cuenta() -> str:
    """Cuenta conectada: nombre, correo y si la publicación está habilitada."""
    try:
        u = _yo()
        return _json({"ok": True, "modo_publicacion": S.modo_publicacion(),
                      "cuenta": {"nombre": u.get("name"), "email": u.get("email"), "persona": u.get("sub")}})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="li_posts")
@tenant_tool
def li_posts(max_resultados: int = 10) -> str:
    """Posts recientes del perfil (autor = cuenta conectada)."""
    try:
        urn = _urn_persona()
        d = _api("GET", "/rest/posts", params={"q": "author", "author": urn, "count": max(1, min(int(max_resultados or 10), 50))})
        posts = [{"id": p.get("id"), "texto": p.get("commentary", ""), "publicado_en": p.get("publishedAt"),
                  "estado": p.get("lifecycleState")} for p in d.get("elements", [])]
        return _json({"ok": True, "posts": posts})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="li_cola")
@tenant_tool
def li_cola(estado: str = "", pieza: str = "") -> str:
    """Publicaciones de LinkedIn en la cola local."""
    try:
        return _json({"ok": True, "modo": S.modo_publicacion(), "cola": COLA.listar(estado, pieza)})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="li_programar")
@tenant_tool
def li_programar(pieza: str, texto: str, publicar_en: str, imagen: str = "", enlace: str = "",
                 titulo_enlace: str = "", contenido_ia: bool = False, contenido_marca: bool = False) -> str:
    """Programa un post de LinkedIn en el perfil. texto: ≤ 3.000 caracteres (las 2 primeras líneas
    deciden el «ver más») con divulgación de afiliación/patrocinio si corresponde. imagen: opcional,
    fichero de la carpeta de la pieza (jpg, png). enlace: opcional, ficha de artículo. publicar_en:
    ISO 8601. En modo privado queda retenida hasta pasar a público (li_reprogramar)."""
    try:
        pieza = S.validar_pieza(pieza)
        if len(texto) > LIMITE_TEXTO:
            raise ValueError(f"El texto supera {LIMITE_TEXTO} caracteres ({len(texto)}).")
        flags = S.flags_pieza(pieza)
        faltas = S.comprobar_divulgacion(texto, afiliacion=flags["afiliacion"],
                                       patrocinio=flags["patrocinio"] or contenido_marca,
                                       ia=contenido_ia or flags["ia"])
        if faltas:
            raise ValueError("Texto rechazado: " + "; ".join(faltas))
        datos: dict[str, Any] = {"texto": texto}
        if imagen:
            p = S.resolver_fichero(pieza, imagen)
            if p.suffix.lower() not in (".jpg", ".jpeg", ".png"):
                raise ValueError("LinkedIn admite imágenes jpg o png en posts.")
            datos["ruta_imagen"] = str(p)
        if enlace:
            datos.update(enlace=enlace, titulo_enlace=titulo_enlace)
        cuando = S.parse_fecha(publicar_en)
        res = COLA.programar(pieza, cuando, datos)
        S.registrar_publicacion(pieza, "linkedin", {"cola": res["id"], "estado": res["estado"], "publicar_en": res["publicar_en"]})
        nota = "" if S.es_publico() else " Modo privado: retenida; al pasar a público hay que reprogramarla (li_reprogramar)."
        return _json({"ok": True, **res, "nota": nota.strip()})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="li_reprogramar")
@tenant_tool
def li_reprogramar(id_cola: str, publicar_en: str) -> str:
    """Cambia la fecha de una publicación de la cola (o libera una retenida tras pasar a modo público)."""
    try:
        return _json({"ok": True, **COLA.reprogramar(id_cola, S.parse_fecha(publicar_en))})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="li_cancelar")
@tenant_tool
def li_cancelar(id_cola: str) -> str:
    """Cancela una publicación pendiente de la cola."""
    try:
        return _json({"ok": True, **COLA.cancelar(id_cola)})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


# ─────────────────────────── histórico en la BD de contenidos ───────────────────────────


def _li_recorrer(esc: Any, progreso: Any, desde: Any) -> dict[str, Any]:
    from shared import historico as H
    from shared import historico_sync as HS

    urn = _urn_persona()
    inicio, n, pagina = 0, 0, 1
    while n < 200:
        d = _api("GET", "/rest/posts", params={"q": "author", "author": urn, "start": inicio, "count": 50})
        elems = d.get("elements", [])
        parar = False
        for p in elems:
            fecha = HS.to_iso(p.get("publishedAt"))
            if desde and fecha and fecha < desde.isoformat():
                parar = True
                break
            texto = p.get("commentary") or ""
            pid = str(p.get("id") or "")
            esc.publicacion({
                "id_externo": pid, "tipo": "post", "titulo": texto[:200], "texto": texto,
                "url": f"https://www.linkedin.com/feed/update/{pid}" if pid else "",
                "estado": "publicada", "publicado_en": fecha,
                "etiquetas": H.hashtags(texto), "comentarios_total": None,
                "metricas": {}, "datos": {"urn": p.get("author")},
            })
            n += 1
        if parar or len(elems) < 50:
            break
        inicio += len(elems)
        progreso(f"posts: página {pagina} ({n})")
        pagina += 1
    en_cola = HS.cola_local(COLA, esc, "linkedin")
    return {"posts_recorridos": n, "cola_local": en_cola}


@mcp.tool(name="li_sincronizar_historico")
@tenant_tool
def li_sincronizar_historico(completo: bool = False, esperar_segundos: int = 0) -> str:
    """Descarga a la BD de contenidos del departamento el histórico de LinkedIn: posts del perfil con
    texto, enlace y fecha, y la cola local (la API de LinkedIn no expone métricas de posts del perfil
    en el scope w_member_social). En segundo plano: consulta con historico_estado (MCP-CONTENIDOS)
    o li_trabajo."""
    try:
        from shared import historico_sync as HS

        _token()
        return HS.dumps(HS.lanzar("linkedin", bool(completo), _li_recorrer, esperar_segundos=int(esperar_segundos or 0)))
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="li_trabajo")
@tenant_tool
def li_trabajo(id_trabajo: str, esperar_segundos: int = 30) -> str:
    """Estado de un trabajo en segundo plano de LinkedIn (p. ej. la sincronización del histórico)."""
    try:
        return _json({"ok": True, **S.esperar_trabajo(id_trabajo, esperar_segundos)})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


if __name__ == "__main__":
    COLA.arrancar()
    mcp.run(transport="sse")
