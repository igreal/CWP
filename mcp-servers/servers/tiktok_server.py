#!/usr/bin/env python3
"""MCP TikTok · publicación de vídeos (Content Posting API, publicación directa) y estadísticas.

Credenciales: TIKTOK_CLIENT_KEY y TIKTOK_CLIENT_SECRET (.env.mac) y el token del usuario en
``datos/subacuatico/credenciales/tiktok.json`` (lo crea ``servers/tiktok_autorizar.py``). El access
token dura 24 h; se renueva solo con el refresh token (365 días).

TikTok no programa por API: ``tt_programar`` deja la publicación en una cola local y un hilo la
publica a su hora. En modo privado la privacidad es SELF_ONLY (solo la ve la cuenta). Mientras la
app no supere la auditoría de TikTok, TikTok solo permite publicar en privado.

Gobierno recomendado en CWP:
  read      tt_cuenta, tt_videos, tt_cola, tt_estado_publicacion
  external  tt_programar, tt_reprogramar, tt_cancelar
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from datetime import timedelta
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import httpx
from mcp.server.fastmcp import FastMCP

from shared import subacuatico as S
from shared.tenant_ctx import tenant_tool

mcp = FastMCP("TikTok", host=os.getenv("MCP_HOST", "0.0.0.0"), port=int(os.getenv("MCP_TIKTOK_PORT", "8123")))

API = "https://open.tiktokapis.com/v2"
_TRANSPORT: Optional[httpx.BaseTransport] = None
CHUNK = 10 * 1024 * 1024


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _token() -> str:
    c = S.cargar_cred("tiktok")
    if not c.get("access_token"):
        raise RuntimeError("TikTok no está autorizado: ejecuta «./cwp-mac.sh tiktok-autorizar» (ver 07-implantacion).")
    from datetime import datetime

    if c.get("expira") and datetime.fromisoformat(c["expira"]) - S.ahora_utc() < timedelta(minutes=10):
        if not c.get("refresh_token"):
            raise RuntimeError("El token de TikTok ha caducado y no hay refresh token: repite tiktok-autorizar.")
        r = httpx.post(f"{API}/oauth/token/", data={"client_key": os.getenv("TIKTOK_CLIENT_KEY", ""),
                                                   "client_secret": os.getenv("TIKTOK_CLIENT_SECRET", ""),
                                                   "grant_type": "refresh_token", "refresh_token": c["refresh_token"]},
                       headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=30, transport=_TRANSPORT)
        r.raise_for_status()
        d = r.json()
        if "access_token" not in d:
            raise RuntimeError(f"TikTok no renovó el token: {d}")
        c.update(access_token=d["access_token"], refresh_token=d.get("refresh_token", c["refresh_token"]),
                 expira=(S.ahora_utc() + timedelta(seconds=int(d.get("expires_in", 86400)))).isoformat())
        S.guardar_cred("tiktok", c)
    return c["access_token"]


def _post(path: str, body: dict[str, Any], params: Optional[dict] = None) -> dict[str, Any]:
    with httpx.Client(timeout=60, transport=_TRANSPORT) as h:
        r = h.post(f"{API}{path}", json=body, params=params,
                   headers={"Authorization": f"Bearer {_token()}", "Content-Type": "application/json; charset=UTF-8"})
    d = r.json() if r.content else {}
    err = (d.get("error") or {})
    if r.status_code >= 400 or (err.get("code") not in (None, "ok")):
        raise RuntimeError(f"TikTok: {err.get('code')} · {err.get('message') or r.text[:300]}")
    return d.get("data") or {}


def plan_trozos(tamano: int, trozo: int = CHUNK) -> list[tuple[int, int]]:
    """Rangos de bytes [inicio, fin] para la subida. TikTok: trozos de 5-64 MB; el último absorbe el resto."""
    if tamano <= 64 * 1024 * 1024:
        return [(0, tamano - 1)]
    n = max(1, math.floor(tamano / trozo))
    rangos = [(i * trozo, (i + 1) * trozo - 1) for i in range(n)]
    rangos[-1] = (rangos[-1][0], tamano - 1)
    return rangos


def creator_info() -> dict[str, Any]:
    return _post("/post/publish/creator_info/query/", {})


def publicar(datos: dict[str, Any]) -> dict[str, Any]:
    p = Path(datos["ruta"])
    tam = p.stat().st_size
    rangos = plan_trozos(tam)
    info = creator_info()
    opciones = info.get("privacy_level_options") or []
    privacidad = "PUBLIC_TO_EVERYONE" if S.es_publico() else "SELF_ONLY"
    if privacidad not in opciones:
        privacidad = "SELF_ONLY" if "SELF_ONLY" in opciones else (opciones[0] if opciones else "SELF_ONLY")
    body = {"post_info": {"title": datos["titulo"], "privacy_level": privacidad,
                          "disable_comment": not datos.get("permitir_comentarios", True),
                          "disable_duet": False, "disable_stitch": False, "video_cover_timestamp_ms": int(datos.get("portada_ms", 1000)),
                          "brand_content_toggle": bool(datos.get("contenido_marca")),
                          "brand_organic_toggle": bool(datos.get("promocion_propia")),
                          "is_aigc": bool(datos.get("contenido_ia"))},
            "source_info": {"source": "FILE_UPLOAD", "video_size": tam,
                            "chunk_size": rangos[0][1] - rangos[0][0] + 1, "total_chunk_count": len(rangos)}}
    d = _post("/post/publish/video/init/", body)
    with open(p, "rb") as f, httpx.Client(timeout=300, transport=_TRANSPORT) as h:
        for ini, fin in rangos:
            f.seek(ini)
            trozo = f.read(fin - ini + 1)
            r = h.put(d["upload_url"], content=trozo, headers={"Content-Type": "video/mp4", "Content-Length": str(len(trozo)),
                                                               "Content-Range": f"bytes {ini}-{fin}/{tam}"})
            r.raise_for_status()
    estado = {}
    for _ in range(30):
        estado = _post("/post/publish/status/fetch/", {"publish_id": d["publish_id"]})
        if estado.get("status") in ("PUBLISH_COMPLETE", "FAILED"):
            break
        time.sleep(10)
    if estado.get("status") == "FAILED":
        raise RuntimeError(f"TikTok rechazó la publicación: {estado.get('fail_reason')}")
    ids = estado.get("publicaly_available_post_id") or estado.get("publicly_available_post_id") or []
    return {"publish_id": d["publish_id"], "estado": estado.get("status"), "privacidad": privacidad, "post_ids": ids}


COLA = S.Cola("tiktok", publicar)


@mcp.tool(name="tt_cuenta")
@tenant_tool
def tt_cuenta() -> str:
    """Cuenta conectada: nombre, opciones de privacidad permitidas, duración máxima y modo de publicación."""
    try:
        info = creator_info()
        return _json({"ok": True, "modo_publicacion": S.modo_publicacion(), **info})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="tt_videos")
@tenant_tool
def tt_videos(max_resultados: int = 20) -> str:
    """Vídeos publicados con visualizaciones, me gusta, comentarios y compartidos."""
    try:
        d = _post("/video/list/", {"max_count": max(1, min(int(max_resultados or 20), 20))},
                  params={"fields": "id,title,create_time,share_url,duration,view_count,like_count,comment_count,share_count"})
        return _json({"ok": True, "videos": d.get("videos", [])})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="tt_cola")
@tenant_tool
def tt_cola(estado: str = "", pieza: str = "") -> str:
    """Publicaciones de TikTok en la cola local."""
    try:
        return _json({"ok": True, "modo": S.modo_publicacion(), "cola": COLA.listar(estado, pieza)})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="tt_estado_publicacion")
@tenant_tool
def tt_estado_publicacion(publish_id: str) -> str:
    """Estado de una publicación enviada a TikTok."""
    try:
        return _json({"ok": True, **_post("/post/publish/status/fetch/", {"publish_id": publish_id})})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="tt_programar")
@tenant_tool
def tt_programar(pieza: str, titulo: str, publicar_en: str, fichero: str = "short.mp4", contenido_ia: bool = True,
                 contenido_marca: bool = False, promocion_propia: bool = False, permitir_comentarios: bool = True) -> str:
    """Programa un vídeo vertical de la carpeta de la pieza en TikTok. titulo: texto con hashtags (≤ 2.200)
    y divulgación de afiliación/patrocinio si corresponde. contenido_ia activa la etiqueta «Contenido
    generado por IA»; contenido_marca = colaboración pagada con una marca; promocion_propia = promoción
    de Subacuático. publicar_en: ISO 8601. En modo privado se publica como SELF_ONLY."""
    try:
        pieza = S.validar_pieza(pieza)
        p = S.resolver_fichero(pieza, fichero)
        if p.suffix.lower() not in (".mp4", ".mov", ".webm"):
            raise ValueError("TikTok necesita un vídeo (mp4, mov o webm).")
        if len(titulo) > 2200:
            raise ValueError("El texto supera 2.200 caracteres.")
        flags = S.flags_pieza(pieza)
        faltas = S.comprobar_divulgacion(titulo, afiliacion=flags["afiliacion"], patrocinio=flags["patrocinio"] or contenido_marca, ia=False)
        if faltas:
            raise ValueError("Texto rechazado: " + "; ".join(faltas))
        cuando = S.parse_fecha(publicar_en)
        res = COLA.programar(pieza, cuando, {"ruta": str(p), "titulo": titulo, "contenido_ia": contenido_ia or flags["ia"],
                                              "contenido_marca": contenido_marca or flags["patrocinio"],
                                              "promocion_propia": promocion_propia, "permitir_comentarios": permitir_comentarios})
        S.registrar_publicacion(pieza, "tiktok", {"cola": res["id"], "estado": res["estado"], "publicar_en": res["publicar_en"]})
        nota = "" if S.es_publico() else " Modo privado: retenida; al pasar a público hay que reprogramarla (tt_reprogramar)."
        return _json({"ok": True, **res, "nota": nota.strip()})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="tt_reprogramar")
@tenant_tool
def tt_reprogramar(id_cola: str, publicar_en: str) -> str:
    """Cambia la fecha de una publicación de la cola (o libera una retenida tras pasar a modo público)."""
    try:
        return _json({"ok": True, **COLA.reprogramar(id_cola, S.parse_fecha(publicar_en))})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="tt_cancelar")
@tenant_tool
def tt_cancelar(id_cola: str) -> str:
    """Cancela una publicación pendiente de la cola."""
    try:
        return _json({"ok": True, **COLA.cancelar(id_cola)})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


if __name__ == "__main__":
    COLA.arrancar()
    mcp.run(transport="sse")
