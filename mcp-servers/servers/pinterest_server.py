#!/usr/bin/env python3
"""MCP Pinterest · publicación de pines y estadísticas (API v5).

Credenciales: PINTEREST_APP_ID y PINTEREST_APP_SECRET (.env.mac) y el token del
usuario en ``datos/subacuatico/credenciales/pinterest.json`` (lo crea
``servers/pinterest_autorizar.py``, scopes boards:read, pins:read, pins:write,
user_accounts:read). El access token dura ~30 días; se renueva con el refresh
token (60 días de gracia, rota en cada uso).

Todo pin necesita una imagen o vídeo con URL pública: los ficheros de la pieza se
suben a WordPress para tenerla (mismo mecanismo que MCP-META). Pinterest no
programa por API en el plan estándar: ``pn_programar`` deja el pin en una cola
local y un hilo lo publica a su hora; en modo privado queda retenida.

Gobierno recomendado en CWP:
  read      pn_cuenta, pn_tableros, pn_pines, pn_cola
  external  pn_programar, pn_reprogramar, pn_cancelar
"""
from __future__ import annotations

import base64
import json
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
from shared import wp_client as W
from shared.tenant_ctx import tenant_tool

mcp = FastMCP("Pinterest", host=os.getenv("MCP_HOST", "0.0.0.0"), port=int(os.getenv("MCP_PINTEREST_PORT", "8133")))

API = "https://api.pinterest.com/v5"
_TRANSPORT: httpx.BaseTransport | None = None
LIMITE_TITULO = 100
LIMITE_DESC = 500


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _token() -> str:
    c = S.cargar_cred("pinterest")
    if not c.get("access_token"):
        raise RuntimeError("Pinterest no está autorizado: ejecuta «./cwp-mac.sh pinterest-autorizar» (ver 07-implantacion).")
    from datetime import datetime

    if c.get("expira") and datetime.fromisoformat(c["expira"]) - S.ahora_utc() < timedelta(hours=12):
        if not c.get("refresh_token"):
            raise RuntimeError("El token de Pinterest ha caducado y no hay refresh token: repite pinterest-autorizar.")
        basic = base64.b64encode(f"{os.getenv('PINTEREST_APP_ID', '')}:{os.getenv('PINTEREST_APP_SECRET', '')}".encode()).decode()
        r = httpx.post(f"{API}/oauth/token",
                       data={"grant_type": "refresh_token", "refresh_token": c["refresh_token"]},
                       headers={"Authorization": f"Basic {basic}",
                                "Content-Type": "application/x-www-form-urlencoded"},
                       timeout=30, transport=_TRANSPORT)
        r.raise_for_status()
        d = r.json()
        if "access_token" not in d:
            raise RuntimeError(f"Pinterest no renovó el token: {d}")
        c.update(access_token=d["access_token"], refresh_token=d.get("refresh_token", c["refresh_token"]),
                 expira=(S.ahora_utc() + timedelta(seconds=int(d.get("expires_in", 2592000)))).isoformat())
        S.guardar_cred("pinterest", c)
    return c["access_token"]


def _api(method: str, path: str, *, body: dict[str, Any] | None = None, params: dict | None = None) -> dict[str, Any]:
    with httpx.Client(timeout=60, transport=_TRANSPORT) as h:
        r = h.request(method, f"{API}{path}", json=body, params=params,
                      headers={"Authorization": f"Bearer {_token()}"})
    d = r.json() if r.content else {}
    if r.status_code >= 400:
        raise RuntimeError(f"Pinterest: {r.status_code} · {d.get('message') or r.text[:300]}")
    return d


def _url_publica(pieza: str, ref: str) -> str:
    """URL pública del medio: https directo o subida a WordPress (mismo patrón que MCP-META)."""
    if ref.startswith("https://"):
        return ref
    p = S.resolver_fichero(pieza, ref)
    previos = (S.metadatos(pieza).get("medios_wordpress") or {}) if pieza else {}
    if p.name in previos and previos[p.name].get("url"):
        return previos[p.name]["url"]
    m = W.subir_medio(p, titulo=p.stem, pieza=pieza)
    if pieza:
        S.actualizar_metadatos(pieza, {"medios_wordpress": {p.name: m}})
    return m["url"]


def _tablero_por_defecto() -> str:
    c = S.cargar_cred("pinterest")
    if c.get("tablero_id"):
        return c["tablero_id"]
    d = _api("GET", "/boards", params={"page_size": 100})
    boards = d.get("items") or []
    if not boards:
        raise RuntimeError("La cuenta de Pinterest no tiene tableros: crea uno en pinterest.com.")
    return str(boards[0]["id"])


def publicar(datos: dict[str, Any]) -> dict[str, Any]:
    body: dict[str, Any] = {
        "board_id": datos.get("tablero_id") or _tablero_por_defecto(),
        "title": datos["titulo"], "description": datos["descripcion"],
        "media_source": {"source_type": "image_url", "url": datos["imagen_url"]},
    }
    if datos.get("enlace"):
        body["link"] = datos["enlace"]
    if datos.get("alt"):
        body["alt_text"] = datos["alt"]
    d = _api("POST", "/pins", body=body)
    return {"id": d.get("id"), "url": d.get("link") or f"https://www.pinterest.com/pin/{d.get('id')}" if d.get("id") else ""}


COLA = S.Cola("pinterest", publicar)


@mcp.tool(name="pn_cuenta")
@tenant_tool
def pn_cuenta() -> str:
    """Cuenta conectada: usuario, nombre, seguidores y tablero por defecto."""
    try:
        u = _api("GET", "/user_account", params={"fields": "username,business_name,follower_count,pin_count"})
        return _json({"ok": True, "modo_publicacion": S.modo_publicacion(),
                      "tablero_defecto": S.cargar_cred("pinterest").get("tablero") or "(el primero de la cuenta)",
                      "cuenta": u})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="pn_tableros")
@tenant_tool
def pn_tableros() -> str:
    """Tableros de la cuenta con su id (para elegir destino del pin)."""
    try:
        d = _api("GET", "/boards", params={"page_size": 100})
        tableros = [{"id": b.get("id"), "nombre": b.get("name"), "pines": b.get("pin_count")} for b in d.get("items", [])]
        return _json({"ok": True, "tableros": tableros})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="pn_pines")
@tenant_tool
def pn_pines(max_resultados: int = 25) -> str:
    """Pines recientes de la cuenta con título, tablero y enlace."""
    try:
        d = _api("GET", "/pins", params={"page_size": max(1, min(int(max_resultados or 25), 100))})
        pines = [{"id": p.get("id"), "titulo": p.get("title"), "tablero": p.get("board_id"),
                  "enlace": p.get("link"), "creado_en": p.get("created_at")} for p in d.get("items", [])]
        return _json({"ok": True, "pines": pines})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="pn_cola")
@tenant_tool
def pn_cola(estado: str = "", pieza: str = "") -> str:
    """Pines en la cola local."""
    try:
        return _json({"ok": True, "modo": S.modo_publicacion(), "cola": COLA.listar(estado, pieza)})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="pn_programar")
@tenant_tool
def pn_programar(pieza: str, titulo: str, descripcion: str, imagen: str, publicar_en: str,
                 enlace: str = "", tablero_id: str = "", alt: str = "", contenido_ia: bool = False,
                 contenido_marca: bool = False) -> str:
    """Programa un pin de Pinterest. titulo ≤ 100, descripcion ≤ 500 (keywords), con divulgación de
    afiliación/patrocinio si corresponde. imagen: obligatoria — fichero jpg/png de la carpeta de la
    pieza (se sube a WordPress para URL pública) o una https directa. enlace: destino del pin.
    tablero_id: opcional (pn_tableros); si falta se usa el primero de la cuenta. publicar_en: ISO 8601.
    En modo privado queda retenida hasta pasar a público (pn_reprogramar)."""
    try:
        pieza = S.validar_pieza(pieza)
        if len(titulo) > LIMITE_TITULO:
            raise ValueError(f"El título supera {LIMITE_TITULO} caracteres ({len(titulo)}).")
        if len(descripcion) > LIMITE_DESC:
            raise ValueError(f"La descripción supera {LIMITE_DESC} caracteres ({len(descripcion)}).")
        flags = S.flags_pieza(pieza)
        faltas = S.comprobar_divulgacion(descripcion, afiliacion=flags["afiliacion"],
                                       patrocinio=flags["patrocinio"] or contenido_marca,
                                       ia=contenido_ia or flags["ia"])
        if faltas:
            raise ValueError("Texto rechazado: " + "; ".join(faltas))
        if not imagen:
            raise ValueError("Todo pin necesita una imagen (fichero de la pieza o URL https).")
        if not imagen.startswith("https://"):
            p = S.resolver_fichero(pieza, imagen)
            if p.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
                raise ValueError("Pinterest admite imágenes jpg, png o webp.")
        datos: dict[str, Any] = {"titulo": titulo, "descripcion": descripcion, "imagen_url": _url_publica(pieza, imagen)}
        if enlace:
            datos["enlace"] = enlace
        if tablero_id:
            datos["tablero_id"] = tablero_id
        if alt:
            datos["alt"] = alt[:500]
        cuando = S.parse_fecha(publicar_en)
        res = COLA.programar(pieza, cuando, datos)
        S.registrar_publicacion(pieza, "pinterest", {"cola": res["id"], "estado": res["estado"], "publicar_en": res["publicar_en"]})
        nota = "" if S.es_publico() else " Modo privado: retenida; al pasar a público hay que reprogramarla (pn_reprogramar)."
        return _json({"ok": True, **res, "nota": nota.strip()})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="pn_reprogramar")
@tenant_tool
def pn_reprogramar(id_cola: str, publicar_en: str) -> str:
    """Cambia la fecha de un pin de la cola (o libera una retenida tras pasar a modo público)."""
    try:
        return _json({"ok": True, **COLA.reprogramar(id_cola, S.parse_fecha(publicar_en))})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="pn_cancelar")
@tenant_tool
def pn_cancelar(id_cola: str) -> str:
    """Cancela un pin pendiente de la cola."""
    try:
        return _json({"ok": True, **COLA.cancelar(id_cola)})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


# ─────────────────────────── histórico en la BD de contenidos ───────────────────────────


def _pn_recorrer(esc: Any, progreso: Any, desde: Any) -> dict[str, Any]:
    from shared import historico as H
    from shared import historico_sync as HS

    marca, n, pagina = None, 0, 1
    while n < 500:
        params: dict[str, Any] = {"page_size": 100}
        if marca:
            params["bookmark"] = marca
        d = _api("GET", "/pins", params=params)
        parar = False
        for p in d.get("items", []):
            fecha = HS.to_iso(p.get("created_at"))
            if desde and fecha and fecha < desde.isoformat():
                parar = True
                break
            texto = p.get("description") or ""
            esc.publicacion({
                "id_externo": str(p.get("id")), "tipo": "pin", "titulo": (p.get("title") or "")[:200], "texto": texto,
                "url": p.get("link") or f"https://www.pinterest.com/pin/{p.get('id')}",
                "estado": "publicada", "publicado_en": fecha,
                "etiquetas": H.hashtags(texto), "comentarios_total": None,
                "metricas": {}, "datos": {"tablero": p.get("board_id"), "media": (p.get("media") or {}).get("images")},
            })
            n += 1
        if parar or not d.get("bookmark"):
            break
        marca = d.get("bookmark")
        progreso(f"pines: página {pagina} ({n})")
        pagina += 1
    en_cola = HS.cola_local(COLA, esc, "pinterest")
    return {"pines_recorridos": n, "cola_local": en_cola}


@mcp.tool(name="pn_sincronizar_historico")
@tenant_tool
def pn_sincronizar_historico(completo: bool = False, esperar_segundos: int = 0) -> str:
    """Descarga a la BD de contenidos del departamento el histórico de Pinterest: pines con título,
    descripción, tablero, enlace y fecha, y la cola local (la API v5 no da métricas de pines en el
    plan estándar). En segundo plano: consulta con historico_estado (MCP-CONTENIDOS) o pn_trabajo."""
    try:
        from shared import historico_sync as HS

        _token()
        return HS.dumps(HS.lanzar("pinterest", bool(completo), _pn_recorrer, esperar_segundos=int(esperar_segundos or 0)))
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="pn_trabajo")
@tenant_tool
def pn_trabajo(id_trabajo: str, esperar_segundos: int = 30) -> str:
    """Estado de un trabajo en segundo plano de Pinterest (p. ej. la sincronización del histórico)."""
    try:
        return _json({"ok": True, **S.esperar_trabajo(id_trabajo, esperar_segundos)})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


if __name__ == "__main__":
    COLA.arrancar()
    mcp.run(transport="sse")
