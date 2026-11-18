#!/usr/bin/env python3
"""MCP Higgsfield · generación de vídeo/imagen con IA (api.higgsfield.ai).

La empresa configura sus credenciales (Key ID + Key Secret) en
Empresa → Integraciones → Higgsfield; el backend las inyecta como
``cwp_ctx.higgsfield``. Sin contexto: variables HF_API_KEY_ID / HF_API_KEY_SECRET.

Flujo: POST al endpoint del modelo → request_id → poll /requests/{id}/status.

Tools: estado, catálogo de modelos, generar, estado de petición, cancelar.
Gobierno recomendado: read → hf_estado/hf_modelos/hf_estado_peticion ·
external → hf_generar/hf_cancelar.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
import urllib.error
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP
from shared.tenant_ctx import section, tenant_tool

mcp = FastMCP("Higgsfield", host=os.getenv("MCP_HOST", "0.0.0.0"),
              port=int(os.getenv("MCP_HIGGSFIELD_PORT", "8130")))

_BASE = "https://api.higgsfield.ai"

# Catálogo orientativo de endpoints conocidos (la API evoluciona; el agente
# puede usar cualquier path documentado en docs.higgsfield.ai).
_MODELOS = [
    {"id": "kling-video/v3.0/std/text-to-video", "descripcion": "Texto a vídeo (Kling 3.0 estándar)", "entrada": "prompt (oblig.), duracion, sonido on/off"},
    {"id": "kling-video/v3.0/pro/text-to-video", "descripcion": "Texto a vídeo (Kling 3.0 pro)", "entrada": "prompt, duracion"},
    {"id": "higgsfield-ai/soul/v2/standard", "descripcion": "Imagen editorial (Soul v2)", "entrada": "prompt"},
    {"id": "higgsfield/genjutsu/motion-transfer/v1.0", "descripcion": "Transfiere movimiento de un vídeo a una imagen", "entrada": "video_url, image_urls[]"},
    {"id": "v1/image2video/dop", "descripcion": "Imagen a vídeo (DoP)", "entrada": "prompt, input_images[]"},
]


def _cfg() -> dict[str, Any]:
    sec = section("higgsfield") or {}
    return {
        "key_id": sec.get("api_key_id") or os.getenv("HF_API_KEY_ID", ""),
        "key_secret": sec.get("api_key_secret") or os.getenv("HF_API_KEY_SECRET", ""),
        "base_url": (sec.get("base_url") or os.getenv("HF_BASE_URL") or _BASE).rstrip("/"),
    }


def _call(method: str, path: str, payload: dict | None = None, timeout: int = 60) -> dict:
    cfg = _cfg()
    if not cfg["key_id"] or not cfg["key_secret"]:
        return {"ok": False, "error": "Sin credenciales Higgsfield. Configúralas en Empresa → Integraciones → Higgsfield."}
    url = path if path.startswith("http") else f"{cfg['base_url']}/{path.lstrip('/')}"
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        url, data=body, method=method,
        headers={
            "Authorization": f"Key {cfg['key_id']}:{cfg['key_secret']}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return {"ok": True, **(json.loads(r.read() or b"{}") or {})}
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read() or b"{}")
        except Exception:
            detail = {}
        return {"ok": False, "error": f"HTTP {e.code}", "detalle": detail or None}
    except Exception as e:
        return {"ok": False, "error": str(e)[:200]}


@mcp.tool()
@tenant_tool
def hf_estado() -> str:
    """Comprueba si la empresa tiene credenciales Higgsfield y si autentican."""
    cfg = _cfg()
    if not cfg["key_id"] or not cfg["key_secret"]:
        return json.dumps({"ok": False, "configurado": False,
                           "error": "Sin credenciales (Empresa → Integraciones → Higgsfield)."})
    # Un request inexistente debe dar 404 (auth ok) — 401/403 = credenciales mal.
    r = _call("GET", "/requests/00000000-0000-0000-0000-000000000000/status")
    if r.get("error") == "HTTP 404":
        return json.dumps({"ok": True, "configurado": True, "auth": "ok",
                           "base_url": cfg["base_url"]})
    if r.get("error") in ("HTTP 401", "HTTP 403"):
        return json.dumps({"ok": False, "configurado": True, "auth": "fallo",
                           "error": r["error"]})
    return json.dumps({"ok": r.get("ok", False), "configurado": True, **{k: v for k, v in r.items() if k != "ok"}})


@mcp.tool()
@tenant_tool
def hf_modelos() -> str:
    """Catálogo orientativo de endpoints de generación disponibles."""
    return json.dumps({"ok": True, "modelos": _MODELOS,
                       "nota": "La API admite más endpoints; ver docs.higgsfield.ai"},
                      ensure_ascii=False)


@mcp.tool()
@tenant_tool
def hf_generar(endpoint: str, parametros_json: str) -> str:
    """Lanza una generación. endpoint: path del modelo (ver hf_modelos),
    p. ej. 'kling-video/v3.0/std/text-to-video'. parametros_json: JSON del body
    documentado para ese modelo (p. ej. {\"prompt\": \"...\"}).
    Devuelve request_id y status_url para seguir con hf_estado_peticion."""
    try:
        body = json.loads(parametros_json or "{}")
    except Exception:
        return json.dumps({"ok": False, "error": "parametros_json no es JSON válido"})
    return json.dumps(_call("POST", endpoint, body), ensure_ascii=False)


@mcp.tool()
@tenant_tool
def hf_estado_peticion(request_id: str) -> str:
    """Estado de una petición (queued/in_progress/completed/failed) y URLs de salida."""
    return json.dumps(_call("GET", f"/requests/{request_id}/status"), ensure_ascii=False)


@mcp.tool()
@tenant_tool
def hf_cancelar(request_id: str) -> str:
    """Cancela una petición en cola que aún no haya empezado a procesarse."""
    return json.dumps(_call("POST", f"/requests/{request_id}/cancel", {}), ensure_ascii=False)


if __name__ == "__main__":
    mcp.run(transport="sse")
