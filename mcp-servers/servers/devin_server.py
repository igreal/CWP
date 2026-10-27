#!/usr/bin/env python3
"""MCP Devin · sesiones de Devin Cloud (SWE-2) como herramienta gobernada.

Los agentes de CWP delegan trabajos a sesiones de Devin: código, investigación
técnica, migraciones… Devin las ejecuta con SWE-2 y el conector trae el estado
y el resultado de vuelta a CWP.

Credenciales por empresa: ``cwp_ctx.devin`` desde ``tenant_integrations``
(provider=devin: api_key, org_id, api_url). Sin contexto: env DEVIN_API_KEY /
DEVIN_ORG_ID / DEVIN_API_URL.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP
from shared.tenant_ctx import section, tenant_tool

mcp = FastMCP("Devin", host=os.getenv("MCP_HOST", "0.0.0.0"), port=int(os.getenv("MCP_DEVIN_PORT", "8126")))

DEFAULT_MODEL = os.getenv("DEVIN_MODEL", "swe")


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _cfg() -> dict[str, Any]:
    sec = section("devin") or {}
    return {
        "api_url": (sec.get("api_url") or os.getenv("DEVIN_API_URL", "https://api.devin.ai")).rstrip("/"),
        "api_key": sec.get("api_key") or os.getenv("DEVIN_API_KEY", ""),
        "org_id": sec.get("org_id") or os.getenv("DEVIN_ORG_ID", ""),
        "modelo": sec.get("modelo") or DEFAULT_MODEL,
    }


def _api(method: str, path: str, payload: Optional[dict] = None) -> Any:
    c = _cfg()
    if not c["api_key"]:
        raise RuntimeError("Sin API key de Devin — configúrala en Empresa → Integraciones → Devin")
    req = urllib.request.Request(
        f"{c['api_url']}{path}", method=method,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={"Authorization": f"Bearer {c['api_key']}",
                 "Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read().decode()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode()[:400]
        raise RuntimeError(f"Devin API {exc.code}: {detail}") from exc


def _base() -> str:
    """Ruta base: /v3/organizations/{org} si hay org, si no /v1."""
    c = _cfg()
    if c["org_id"]:
        return f"/v3/organizations/{c['org_id']}"
    return "/v1"


# ─────────────────────────── tools ───────────────────────────


@mcp.tool()
@tenant_tool
def devin_estado() -> str:
    """Comprueba la conexión con la API de Devin (credenciales y org)."""
    c = _cfg()
    if not c["api_key"]:
        return _json({"ok": False, "error": "Sin API key de Devin configurada"})
    try:
        # listar 1 sesión como sondeo de auth
        r = _api("GET", f"{_base()}/sessions?limit=1")
        n = len(r.get("sessions", r if isinstance(r, list) else []))
        return _json({"ok": True, "api_url": c["api_url"], "org_id": c["org_id"] or "(cuenta personal)",
                      "sesiones_visibles": n})
    except Exception as exc:  # noqa: BLE001
        return _json({"ok": False, "error": str(exc)[:300]})


@mcp.tool()
@tenant_tool
def devin_crear_sesion(prompt: str, titulo: str = "", modelo: str = "", etiquetas: str = "[]") -> str:
    """Crea una sesión de Devin (agente SWE) con un encargo.

    prompt: la descripción completa del trabajo (contexto, repo, objetivo).
    modelo: 'swe' (por defecto), 'swe-2', 'swe-2-high'… según el plan.
    etiquetas: JSON de strings para clasificar la sesión.
    """
    c = _cfg()
    payload: dict[str, Any] = {"prompt": prompt, "model_id": modelo or c["modelo"]}
    if titulo: payload["title"] = titulo
    tags = json.loads(etiquetas or "[]")
    if tags: payload["tags"] = tags
    try:
        r = _api("POST", f"{_base()}/sessions", payload)
        return _json({"ok": True, "session_id": r.get("session_id") or r.get("id"),
                      "url": r.get("url") or r.get("session_url"), "raw": r})
    except Exception as exc:  # noqa: BLE001
        return _json({"ok": False, "error": str(exc)[:300]})


@mcp.tool()
@tenant_tool
def devin_enviar_mensaje(session_id: str, mensaje: str) -> str:
    """Envía un mensaje a una sesión de Devin en curso (instrucción, aclaración, bloqueo)."""
    try:
        r = _api("POST", f"{_base()}/sessions/{session_id}/messages", {"message": mensaje})
        return _json({"ok": True, "session_id": session_id, "raw": r})
    except Exception as exc:  # noqa: BLE001
        return _json({"ok": False, "error": str(exc)[:300]})


@mcp.tool()
@tenant_tool
def devin_sesion(session_id: str) -> str:
    """Estado y resultado de una sesión de Devin (status, salida, urls, uso)."""
    try:
        r = _api("GET", f"{_base()}/sessions/{session_id}")
        keep = {k: r.get(k) for k in ("session_id", "id", "title", "status", "status_enum",
                                      "structured_output", "pull_request", "url", "session_url",
                                      "created_at", "updated_at", "messages") if r.get(k) is not None}
        return _json(keep or r)
    except Exception as exc:  # noqa: BLE001
        return _json({"ok": False, "error": str(exc)[:300]})


@mcp.tool()
@tenant_tool
def devin_sesiones(limite: int = 20, estado: str = "") -> str:
    """Sesiones recientes de Devin. estado: filtra por status si se indica."""
    try:
        path = f"{_base()}/sessions?limit={min(limite, 100)}"
        if estado: path += f"&status={estado}"
        r = _api("GET", path)
        items = r.get("sessions", r if isinstance(r, list) else [])
        out = [{k: s.get(k) for k in ("session_id", "id", "title", "status", "created_at", "url")}
               for s in items]
        return _json({"sesiones": out, "total": len(out)})
    except Exception as exc:  # noqa: BLE001
        return _json({"ok": False, "error": str(exc)[:300]})


@mcp.tool()
@tenant_tool
def devin_cancelar(session_id: str) -> str:
    """Cancela/archiva una sesión de Devin."""
    for method, path in (("POST", f"{_base()}/sessions/{session_id}/terminate"),
                         ("DELETE", f"{_base()}/sessions/{session_id}")):
        try:
            r = _api(method, path)
            return _json({"ok": True, "session_id": session_id, "via": path.split("/")[-1], "raw": r})
        except Exception:  # noqa: BLE001
            continue
    return _json({"ok": False, "error": "La API no aceptó ni terminate ni delete"})


if __name__ == "__main__":
    mcp.run(transport="sse")
