#!/usr/bin/env python3
"""MCP X (Twitter) · publicación de posts y estadísticas (API v2).

Credenciales: X_CLIENT_ID y X_CLIENT_SECRET (.env.mac) y el token del usuario en
``datos/subacuatico/credenciales/x.json`` (lo crea ``servers/x_autorizar.py``,
OAuth 2.0 con PKCE, scopes tweet.read, tweet.write, users.read, offline.access,
media.write). El access token dura ~2 h; se renueva solo con el refresh token.

X no programa por API: ``x_programar`` deja el post en una cola local y un hilo lo
publica a su hora. En modo privado la cola retiene la publicación hasta pasar a
modo público (igual que Instagram/TikTok).

La subida de imágenes usa ``/2/media/upload``; en el plan gratuito de X solo hay
posts de texto (la subida devuelve error y la tool lo explica).

Gobierno recomendado en CWP:
  read      x_cuenta, x_posts, x_cola
  external  x_programar, x_reprogramar, x_cancelar
"""
from __future__ import annotations

import base64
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

mcp = FastMCP("X", host=os.getenv("MCP_HOST", "0.0.0.0"), port=int(os.getenv("MCP_X_PORT", "8131")))

API = "https://api.x.com"
_UPLOAD = "https://upload.x.com"
_TRANSPORT: httpx.BaseTransport | None = None
LIMITE_TEXTO = 280


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _token() -> str:
    c = S.cargar_cred("x")
    if not c.get("access_token"):
        raise RuntimeError("X no está autorizado: ejecuta «./cwp-mac.sh x-autorizar» (ver 07-implantacion).")
    from datetime import datetime

    if c.get("expira") and datetime.fromisoformat(c["expira"]) - S.ahora_utc() < timedelta(minutes=10):
        if not c.get("refresh_token"):
            raise RuntimeError("El token de X ha caducado y no hay refresh token: repite x-autorizar.")
        basic = base64.b64encode(f"{os.getenv('X_CLIENT_ID', '')}:{os.getenv('X_CLIENT_SECRET', '')}".encode()).decode()
        r = httpx.post(f"{API}/2/oauth2/token",
                       data={"grant_type": "refresh_token", "refresh_token": c["refresh_token"]},
                       headers={"Authorization": f"Basic {basic}",
                                "Content-Type": "application/x-www-form-urlencoded"},
                       timeout=30, transport=_TRANSPORT)
        r.raise_for_status()
        d = r.json()
        if "access_token" not in d:
            raise RuntimeError(f"X no renovó el token: {d}")
        c.update(access_token=d["access_token"], refresh_token=d.get("refresh_token", c["refresh_token"]),
                 expira=(S.ahora_utc() + timedelta(seconds=int(d.get("expires_in", 7200)))).isoformat())
        S.guardar_cred("x", c)
    return c["access_token"]


def _api(method: str, path: str, *, body: dict[str, Any] | None = None, params: dict | None = None,
         base: str = API) -> dict[str, Any]:
    with httpx.Client(timeout=60, transport=_TRANSPORT) as h:
        r = h.request(method, f"{base}{path}", json=body, params=params,
                      headers={"Authorization": f"Bearer {_token()}"})
    d = r.json() if r.content else {}
    if r.status_code >= 400:
        detalle = d.get("detail") or d.get("title") or (d.get("errors") or [{}])[0].get("message") or r.text[:300]
        raise RuntimeError(f"X: {r.status_code} · {detalle}")
    return d


def _yo() -> dict[str, Any]:
    return _api("GET", "/2/users/me", params={"user.fields": "id,name,username,public_metrics"}).get("data") or {}


def _subir_imagen(ruta: Path) -> str:
    """Sube una imagen (INIT/APPEND/FINALIZE sencillo de un bloque) y devuelve el media_id."""
    datos = ruta.read_bytes()
    tipo = mimetypes.guess_type(ruta.name)[0] or "image/jpeg"
    body = {"media": {"media_category": "tweet_image", "media_type": tipo, "total_bytes": len(datos)}}
    d = _api("POST", "/2/media/upload", body={"commands": [{"command": "INIT", **body["media"]}]}, base=_UPLOAD)
    media_id = str((d.get("data") or {}).get("id") or d.get("media_id") or "")
    if not media_id:
        raise RuntimeError(f"X no aceptó la imagen: {d}")
    r = httpx.post(f"{_UPLOAD}/2/media/upload", headers={"Authorization": f"Bearer {_token()}"},
                   data={"command": "APPEND", "media_id": media_id, "segment_index": "0"},
                   files={"media": (ruta.name, datos, tipo)}, timeout=120, transport=_TRANSPORT)
    if r.status_code >= 400:
        raise RuntimeError(f"X subió mal la imagen ({r.status_code}): {r.text[:300]}")
    fin = _api("POST", "/2/media/upload", body={"command": "FINALIZE", "media_id": media_id}, base=_UPLOAD)
    info = (fin.get("data") or {})
    if info.get("processing_info"):
        import time
        for _ in range(15):
            chk = _api("GET", f"/2/media/upload", params={"command": "STATUS", "media_id": media_id}, base=_UPLOAD)
            pi = (chk.get("data") or {}).get("processing_info") or {}
            if pi.get("state") in ("succeeded", "failed"):
                if pi.get("state") == "failed":
                    raise RuntimeError(f"X no procesó la imagen: {pi.get('error')}")
                break
            time.sleep(pi.get("check_after_secs", 2))
    return media_id


def publicar(datos: dict[str, Any]) -> dict[str, Any]:
    body: dict[str, Any] = {"text": datos["texto"]}
    if datos.get("ruta_imagen"):
        mid = _subir_imagen(Path(datos["ruta_imagen"]))
        body["media"] = {"media_ids": [mid]}
    d = _api("POST", "/2/tweets", body=body).get("data") or {}
    return {"id": d.get("id"), "texto": d.get("text"), "url": f"https://x.com/i/web/status/{d.get('id')}" if d.get("id") else ""}


COLA = S.Cola("x", publicar)


@mcp.tool(name="x_cuenta")
@tenant_tool
def x_cuenta() -> str:
    """Cuenta conectada: usuario, nombre y métricas públicas (seguidores, posts)."""
    try:
        return _json({"ok": True, "modo_publicacion": S.modo_publicacion(), "cuenta": _yo()})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="x_posts")
@tenant_tool
def x_posts(max_resultados: int = 10) -> str:
    """Posts recientes de la cuenta con me gusta, respuestas, retweets e impresiones."""
    try:
        me = _yo()
        d = _api("GET", f"/2/users/{me['id']}/tweets",
                 params={"max_results": max(5, min(int(max_resultados or 10), 100)),
                         "tweet.fields": "created_at,public_metrics,text"})
        return _json({"ok": True, "posts": d.get("data", [])})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="x_cola")
@tenant_tool
def x_cola(estado: str = "", pieza: str = "") -> str:
    """Publicaciones de X en la cola local."""
    try:
        return _json({"ok": True, "modo": S.modo_publicacion(), "cola": COLA.listar(estado, pieza)})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="x_programar")
@tenant_tool
def x_programar(pieza: str, texto: str, publicar_en: str, imagen: str = "", contenido_ia: bool = False,
                contenido_marca: bool = False) -> str:
    """Programa un post de X. texto: ≤ 280 caracteres con hashtags y divulgación de afiliación/
    patrocinio si corresponde. imagen: opcional, fichero de la carpeta de la pieza (jpg, png, gif,
    webp; en el plan gratuito de X no se admiten medios). publicar_en: ISO 8601. En modo privado
    queda retenida hasta pasar a público (x_reprogramar)."""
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
            if p.suffix.lower() not in (".jpg", ".jpeg", ".png", ".gif", ".webp"):
                raise ValueError("X admite imágenes jpg, png, gif o webp.")
            datos["ruta_imagen"] = str(p)
        cuando = S.parse_fecha(publicar_en)
        res = COLA.programar(pieza, cuando, datos)
        S.registrar_publicacion(pieza, "x", {"cola": res["id"], "estado": res["estado"], "publicar_en": res["publicar_en"]})
        nota = "" if S.es_publico() else " Modo privado: retenida; al pasar a público hay que reprogramarla (x_reprogramar)."
        return _json({"ok": True, **res, "nota": nota.strip()})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="x_reprogramar")
@tenant_tool
def x_reprogramar(id_cola: str, publicar_en: str) -> str:
    """Cambia la fecha de una publicación de la cola (o libera una retenida tras pasar a modo público)."""
    try:
        return _json({"ok": True, **COLA.reprogramar(id_cola, S.parse_fecha(publicar_en))})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="x_cancelar")
@tenant_tool
def x_cancelar(id_cola: str) -> str:
    """Cancela una publicación pendiente de la cola."""
    try:
        return _json({"ok": True, **COLA.cancelar(id_cola)})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


# ─────────────────────────── histórico en la BD de contenidos ───────────────────────────


def _x_recorrer(esc: Any, progreso: Any, desde: Any) -> dict[str, Any]:
    from shared import historico as H
    from shared import historico_sync as HS

    me = _yo()
    token, n, pagina = None, 0, 1
    while n < 200:
        params: dict[str, Any] = {"max_results": 100,
                                  "tweet.fields": "created_at,public_metrics,text,entities"}
        if token:
            params["pagination_token"] = token
        d = _api("GET", f"/2/users/{me['id']}/tweets", params=params)
        parar = False
        for t in d.get("data", []):
            fecha = HS.to_iso(t.get("created_at"))
            if desde and fecha and fecha < desde.isoformat():
                parar = True
                break
            m = t.get("public_metrics") or {}
            texto = t.get("text") or ""
            esc.publicacion({
                "id_externo": str(t["id"]), "tipo": "post", "titulo": texto[:200], "texto": texto,
                "url": f"https://x.com/i/web/status/{t['id']}", "estado": "publicada", "publicado_en": fecha,
                "etiquetas": H.hashtags(texto), "comentarios_total": m.get("reply_count"),
                "metricas": {"impresiones": m.get("impression_count"), "me_gusta": m.get("like_count"),
                             "comentarios": m.get("reply_count"), "compartidos": m.get("retweet_count"),
                             "guardados": m.get("bookmark_count")},
                "datos": {},
            })
            n += 1
        if parar or not (d.get("meta") or {}).get("next_token"):
            break
        token = d["meta"]["next_token"]
        progreso(f"posts: página {pagina} ({n})")
        pagina += 1
    en_cola = HS.cola_local(COLA, esc, "x")
    return {"posts_recorridos": n, "cola_local": en_cola}


@mcp.tool(name="x_sincronizar_historico")
@tenant_tool
def x_sincronizar_historico(completo: bool = False, esperar_segundos: int = 0) -> str:
    """Descarga a la BD de contenidos del departamento el histórico de X: posts con texto, enlace,
    fecha y métricas (impresiones, me gusta, respuestas, retweets, guardados; foto diaria) y la cola
    local. completo=true recorre hasta 200 posts; si no, lo nuevo. En segundo plano: consulta el
    avance con historico_estado (MCP-CONTENIDOS) o x_trabajo."""
    try:
        from shared import historico_sync as HS

        _token()
        return HS.dumps(HS.lanzar("x", bool(completo), _x_recorrer, esperar_segundos=int(esperar_segundos or 0)))
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="x_trabajo")
@tenant_tool
def x_trabajo(id_trabajo: str, esperar_segundos: int = 30) -> str:
    """Estado de un trabajo en segundo plano de X (p. ej. la sincronización del histórico)."""
    try:
        return _json({"ok": True, **S.esperar_trabajo(id_trabajo, esperar_segundos)})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


if __name__ == "__main__":
    COLA.arrancar()
    mcp.run(transport="sse")
