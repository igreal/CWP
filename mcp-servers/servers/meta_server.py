#!/usr/bin/env python3
"""MCP Instagram (Meta) · cuenta profesional @subacuatico_web: publicaciones, reels, historias,
comentarios y estadísticas, con la API de Instagram con inicio de sesión de Instagram
(graph.instagram.com).

Credenciales: ``datos/subacuatico/credenciales/instagram.json`` con ``access_token`` (de larga
duración, 60 días) e ``ig_user_id``; las crea ``servers/meta_autorizar.py``. El conector renueva
el token solo cuando le quedan menos de 15 días.

Instagram no programa publicaciones por API: ``ig_programar`` las deja en una cola local y un
hilo las publica a su hora (solo en modo público; en modo privado quedan retenidas).
Instagram descarga los medios desde una URL pública: si el fichero está en la carpeta de la
pieza, se sube antes a la biblioteca de medios de WordPress.

Gobierno recomendado en CWP:
  read      ig_cuenta, ig_publicaciones, ig_estadisticas_publicacion, ig_estadisticas_cuenta,
            ig_limite, ig_cola, ig_comentarios
  external  ig_programar, ig_reprogramar, ig_cancelar, ig_responder_comentario
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import httpx
from mcp.server.fastmcp import FastMCP

from shared import subacuatico as S
from shared import wp_client as W
from shared.tenant_ctx import tenant_tool

mcp = FastMCP("Instagram", host=os.getenv("MCP_HOST", "0.0.0.0"), port=int(os.getenv("MCP_META_PORT", "8122")))

API = os.getenv("IG_GRAPH_URL", "https://graph.instagram.com")
VERSION = os.getenv("IG_API_VERSION", "v25.0")
_TRANSPORT: Optional[httpx.BaseTransport] = None
TIPOS = ("IMAGE", "CAROUSEL", "REELS", "STORIES")


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _cred() -> dict[str, Any]:
    c = S.cargar_cred("instagram")
    if not c.get("access_token") or not c.get("ig_user_id"):
        raise RuntimeError("Instagram no está autorizado: ejecuta «./cwp-mac.sh instagram-autorizar» (ver 07-implantacion).")
    exp = c.get("expira")
    if exp:
        quedan = datetime.fromisoformat(exp) - S.ahora_utc()
        if quedan < timedelta(days=15):
            try:
                r = httpx.get(f"{API}/refresh_access_token", params={"grant_type": "ig_refresh_token", "access_token": c["access_token"]},
                              timeout=30, transport=_TRANSPORT)
                r.raise_for_status()
                d = r.json()
                c["access_token"] = d["access_token"]
                c["expira"] = (S.ahora_utc() + timedelta(seconds=int(d.get("expires_in", 5184000)))).isoformat()
                S.guardar_cred("instagram", c)
            except Exception:  # noqa: BLE001
                if quedan < timedelta(0):
                    raise RuntimeError("El token de Instagram ha caducado: repite «./cwp-mac.sh instagram-autorizar».")
    return c


def _call(method: str, path: str, **params: Any) -> Any:
    c = _cred()
    params = {k: v for k, v in params.items() if v is not None and v != ""}
    params["access_token"] = c["access_token"]
    url = f"{API}/{VERSION}/{path.lstrip('/')}"
    with httpx.Client(timeout=60, transport=_TRANSPORT) as h:
        r = h.request(method, url, params=params if method == "GET" else None, data=params if method != "GET" else None)
        r.raise_for_status()
        return r.json()


def _uid() -> str:
    return _cred()["ig_user_id"]


def url_publica(pieza: str, ref: str) -> str:
    """URL pública de un medio: si ya es https se usa; si es un fichero de la pieza se sube a WordPress."""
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


def _esperar_contenedor(cid: str, limite_s: int = 300) -> None:
    fin = time.time() + limite_s
    while True:
        st = _call("GET", cid, fields="status_code,status").get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram no pudo procesar el medio ({st}).")
        if time.time() > fin:
            raise RuntimeError("Instagram sigue procesando el medio tras 5 minutos.")
        time.sleep(10)


def _es_video(ref: str) -> bool:
    return ref.lower().split("?")[0].endswith((".mp4", ".mov"))


def publicar(datos: dict[str, Any]) -> dict[str, Any]:
    """Crea los contenedores y publica (lo llama la cola a la hora programada)."""
    uid, tipo, urls, caption = _uid(), datos["tipo"], datos["urls"], datos.get("texto", "")
    if tipo == "CAROUSEL":
        hijos = []
        for u in urls:
            k = {"is_carousel_item": "true", ("video_url" if _es_video(u) else "image_url"): u}
            if _es_video(u):
                k["media_type"] = "VIDEO"
            hijos.append(_call("POST", f"{uid}/media", **k)["id"])
        for h in hijos:
            _esperar_contenedor(h)
        cont = _call("POST", f"{uid}/media", media_type="CAROUSEL", children=",".join(hijos), caption=caption)["id"]
    elif tipo == "REELS":
        cont = _call("POST", f"{uid}/media", media_type="REELS", video_url=urls[0], caption=caption,
                     cover_url=datos.get("portada_url"), share_to_feed="true")["id"]
    elif tipo == "STORIES":
        k = {("video_url" if _es_video(urls[0]) else "image_url"): urls[0]}
        cont = _call("POST", f"{uid}/media", media_type="STORIES", **k)["id"]
    else:
        cont = _call("POST", f"{uid}/media", image_url=urls[0], caption=caption, alt_text=datos.get("texto_alternativo"))["id"]
    _esperar_contenedor(cont)
    mid = _call("POST", f"{uid}/media_publish", creation_id=cont)["id"]
    info = _call("GET", mid, fields="permalink,timestamp,media_type")
    return {"media_id": mid, "url": info.get("permalink"), "publicado": info.get("timestamp"), "tipo": tipo}


COLA = S.Cola("instagram", publicar)


@mcp.tool(name="ig_cuenta")
@tenant_tool
def ig_cuenta() -> str:
    """Cuenta conectada: usuario, seguidores, publicaciones y modo de publicación."""
    try:
        d = _call("GET", "me", fields="user_id,username,name,followers_count,follows_count,media_count,account_type")
        return _json({"ok": True, **d, "modo_publicacion": S.modo_publicacion(), "token_expira": _cred().get("expira")})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="ig_publicaciones")
@tenant_tool
def ig_publicaciones(max_resultados: int = 25) -> str:
    """Últimas publicaciones con me gusta, comentarios y enlace."""
    try:
        d = _call("GET", f"{_uid()}/media", limit=max(1, min(int(max_resultados or 25), 100)),
                  fields="id,caption,media_type,media_product_type,permalink,timestamp,like_count,comments_count")
        return _json({"ok": True, "publicaciones": d.get("data", [])})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="ig_estadisticas_publicacion")
@tenant_tool
def ig_estadisticas_publicacion(media_id: str, metricas: str = "reach,views,likes,comments,shares,saved,total_interactions") -> str:
    """Estadísticas de una publicación o reel (alcance, visualizaciones, guardados, compartidos…)."""
    try:
        d = _call("GET", f"{media_id}/insights", metric=metricas)
        return _json({"ok": True, "metricas": {m["name"]: (m.get("values") or [{}])[0].get("value", m.get("total_value", {}).get("value"))
                                               for m in d.get("data", [])}})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="ig_estadisticas_cuenta")
@tenant_tool
def ig_estadisticas_cuenta(dias: int = 7, metricas: str = "reach,views,accounts_engaged,total_interactions,follows_and_unfollows,profile_links_taps") -> str:
    """Estadísticas de la cuenta en los últimos `dias` (máx. 30)."""
    try:
        hasta = int(time.time())
        desde = hasta - max(1, min(int(dias or 7), 30)) * 86400
        d = _call("GET", f"{_uid()}/insights", metric=metricas, period="day", metric_type="total_value", since=desde, until=hasta)
        return _json({"ok": True, "dias": dias, "metricas": {m["name"]: (m.get("total_value") or {}).get("value") for m in d.get("data", [])}})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="ig_limite")
@tenant_tool
def ig_limite() -> str:
    """Publicaciones por API usadas en las últimas 24 h y el máximo permitido."""
    try:
        d = _call("GET", f"{_uid()}/content_publishing_limit", fields="config,quota_usage")
        return _json({"ok": True, **((d.get("data") or [{}])[0])})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="ig_cola")
@tenant_tool
def ig_cola(estado: str = "", pieza: str = "") -> str:
    """Publicaciones programadas en la cola local (programada, retenida_modo_privado, publicada, error…)."""
    try:
        return _json({"ok": True, "modo": S.modo_publicacion(), "cola": COLA.listar(estado, pieza)})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="ig_programar")
@tenant_tool
def ig_programar(pieza: str, tipo: str, ficheros: str, texto: str, publicar_en: str, portada: str = "",
                 texto_alternativo: str = "") -> str:
    """Programa una publicación de Instagram. tipo: IMAGE, CAROUSEL (2-10 ficheros), REELS (vídeo vertical
    9:16, 3-90 s) o STORIES. ficheros: nombres de la carpeta de la pieza separados por comas (o URLs https).
    texto: pie de foto (≤ 2.200 caracteres, ≤ 30 hashtags) con la divulgación de afiliación/patrocinio/IA
    cuando corresponda. publicar_en: ISO 8601. En modo privado queda retenida."""
    try:
        pieza = S.validar_pieza(pieza)
        tipo = (tipo or "").upper()
        if tipo not in TIPOS:
            raise ValueError(f"tipo debe ser uno de {TIPOS}")
        refs = [x.strip() for x in ficheros.split(",") if x.strip()]
        if not refs or (tipo == "CAROUSEL" and not 2 <= len(refs) <= 10) or (tipo != "CAROUSEL" and len(refs) != 1):
            raise ValueError("Número de ficheros incorrecto para el tipo.")
        if tipo == "REELS" and not _es_video(refs[0]):
            raise ValueError("Un reel necesita un vídeo .mp4.")
        if len(texto) > 2200 or texto.count("#") > 30:
            raise ValueError("Pie de foto demasiado largo (2.200) o con más de 30 hashtags.")
        flags = S.flags_pieza(pieza)
        if tipo != "STORIES":
            faltas = S.comprobar_divulgacion(texto, **flags)
            if faltas:
                raise ValueError("Pie de foto rechazado: " + "; ".join(faltas))
        cuando = S.parse_fecha(publicar_en)
        if cuando < S.ahora_utc() - timedelta(minutes=5):
            raise ValueError("La fecha ya ha pasado.")
        urls = [url_publica(pieza, r) for r in refs]
        datos = {"tipo": tipo, "urls": urls, "texto": texto, "texto_alternativo": texto_alternativo,
                 "portada_url": url_publica(pieza, portada) if portada else None}
        res = COLA.programar(pieza, cuando, datos)
        S.registrar_publicacion(pieza, f"instagram_{tipo.lower()}", {"cola": res["id"], "estado": res["estado"], "publicar_en": res["publicar_en"]})
        return _json({"ok": True, **res})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="ig_reprogramar")
@tenant_tool
def ig_reprogramar(id_cola: str, publicar_en: str) -> str:
    """Cambia la fecha de una publicación de la cola (también para liberar una retenida al pasar a modo público)."""
    try:
        return _json({"ok": True, **COLA.reprogramar(id_cola, S.parse_fecha(publicar_en))})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="ig_cancelar")
@tenant_tool
def ig_cancelar(id_cola: str) -> str:
    """Cancela una publicación pendiente de la cola."""
    try:
        return _json({"ok": True, **COLA.cancelar(id_cola)})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="ig_comentarios")
@tenant_tool
def ig_comentarios(media_id: str, max_resultados: int = 50) -> str:
    """Comentarios de una publicación con sus respuestas."""
    try:
        d = _call("GET", f"{media_id}/comments", fields="id,text,username,timestamp,like_count,replies{id,text,username}",
                  limit=max(1, min(int(max_resultados or 50), 100)))
        return _json({"ok": True, "comentarios": d.get("data", [])})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="ig_responder_comentario")
@tenant_tool
def ig_responder_comentario(id_comentario: str, texto: str) -> str:
    """Responde a un comentario como la cuenta."""
    try:
        d = _call("POST", f"{id_comentario}/replies", message=texto)
        return _json({"ok": True, "id": d.get("id")})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


if __name__ == "__main__":
    COLA.arrancar()
    mcp.run(transport="sse")
