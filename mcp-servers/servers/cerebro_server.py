#!/usr/bin/env python3
"""MCP «Cerebro» — la puerta del segundo cerebro para LLMs y agentes externos.

Transporte streamable-http (a diferencia del resto de MCP internos, que van por
SSE dentro de la red docker): se expone por el proxy inverso del NAS para que
cualquier LLM (Claude, ChatGPT, Devin, agentes a medida) consulte el
conocimiento de CWP desde fuera.

Seguridad en dos capas:
  1. Externa: ``Authorization: Bearer <CEREBRO_TOKEN>`` lo valida aquí mismo
     (middleware ASGI); sin CEREBRO_TOKEN configurado el servidor NO arranca.
  2. Interna: este servicio llama a /api/internal/cerebro/* del backend con
     X-CWP-Internal, como cualquier otro conector.

Perímetro (lo impone el backend):
  · lectura: todo el conocimiento del tenant;
  · escritura: solo inbox/ (cuarentena que revisa el agente curador).

Gobierno recomendado en CWP: NO conceder estas tools a agentes internos — para
eso están las tools de conocimiento nativas. Este servidor es para clientes
externos, no forma parte del allowlist de agentes.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP

PORT = int(os.getenv("MCP_CEREBRO_PORT", "8140"))
API = os.getenv("CWP_API", "http://backend:8000").rstrip("/") + "/api/internal/cerebro"
INTERNAL = os.getenv("CWP_INTERNAL_TOKEN", "")
TOKEN = os.getenv("CEREBRO_TOKEN", "")          # Bearer público (obligatorio)
TENANT = os.getenv("CEREBRO_TENANT", "")        # slug/uuid; vacío = tenant por defecto

mcp = FastMCP("Cerebro", host=os.getenv("MCP_HOST", "0.0.0.0"), port=PORT)


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _http(method: str, path: str, payload: dict | None = None, params: str = "") -> dict:
    q = f"tenant={urllib.parse.quote(TENANT)}" if TENANT else ""
    if params:
        q = f"{q}&{params}" if q else params
    req = urllib.request.Request(
        f"{API}{path}{'?' + q if q else ''}",
        method=method,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={"Content-Type": "application/json", "X-CWP-Internal": INTERNAL},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as exc:
        return {"ok": False, "error": f"HTTP {exc.code}: {exc.read().decode()[:300]}"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@mcp.tool(name="cerebro_estado")
def cerebro_estado() -> str:
    """Estado del segundo cerebro: áreas, nº de documentos y chunks indexados."""
    return _json(_http("GET", "/estado"))


@mcp.tool(name="cerebro_buscar")
def cerebro_buscar(consulta: str, limite: int = 8, modo: str = "semantico") -> str:
    """Busca en el segundo cerebro. modo=semantico (por significado, embeddings)
    o modo=texto (literal, todas las palabras deben aparecer). Devuelve rutas +
    extractos ordenados por similitud; lee el documento con cerebro_leer."""
    params = urllib.parse.urlencode({
        "q": consulta, "limite": max(1, min(int(limite), 20)), "modo": modo,
    })
    return _json(_http("GET", "/buscar", params=params))


@mcp.tool(name="cerebro_listar")
def cerebro_listar(ruta: str = "") -> str:
    """Lista áreas (sin ruta) o el contenido de una carpeta del conocimiento."""
    return _json(_http("GET", "/listar", params=urllib.parse.urlencode({"path": ruta})))


@mcp.tool(name="cerebro_leer")
def cerebro_leer(ruta: str, desde: int = 0) -> str:
    """Lee un documento del segundo cerebro por su ruta (devuelta por buscar/
    listar). Si sale «truncado», continúa con desde=«siguiente_desde»."""
    params = urllib.parse.urlencode({"path": ruta, "desde": max(0, int(desde))})
    return _json(_http("GET", "/leer", params=params))


@mcp.tool(name="cerebro_guardar")
def cerebro_guardar(ruta: str, contenido: str, motivo: str = "") -> str:
    """Guarda una nota en la bandeja inbox/ del segundo cerebro (cuarentena:
    el curador la revisa antes de integrarla en el conocimiento). La ruta se
    fuerza bajo inbox/ aunque no se indique."""
    return _json(_http("PUT", "/guardar",
                       {"ruta": ruta, "contenido": contenido, "motivo": motivo}))


def _auth_app():
    """ASGI app del MCP envuelta con Bearer auth (fail-closed)."""
    app = mcp.streamable_http_app()

    async def middleware(scope, receive, send):
        if scope["type"] == "http":
            if scope.get("path") == "/health":
                await _health(send)
                return
            auth = dict(scope.get("headers") or []).get(b"authorization", b"")
            if auth != f"Bearer {TOKEN}".encode():
                await _deny(send)
                return
        await app(scope, receive, send)

    async def _health(send):
        body = b'{"ok": true, "servicio": "mcp-cerebro"}'
        await send({"type": "http.response.start", "status": 200,
                    "headers": [(b"content-type", b"application/json"),
                                (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})

    async def _deny(send):
        body = b'{"error": "unauthorized"}'
        await send({"type": "http.response.start", "status": 401,
                    "headers": [(b"content-type", b"application/json"),
                                (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})

    return middleware


if __name__ == "__main__":
    if not TOKEN:
        print("✗ CEREBRO_TOKEN vacío: el MCP público exige Bearer token (fail-closed)",
              file=sys.stderr)
        sys.exit(1)
    import uvicorn

    uvicorn.run(_auth_app(), host="0.0.0.0", port=PORT)
