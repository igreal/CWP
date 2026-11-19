"""Cliente MCP (SSE) para servidores externos registrados en CWP."""
from __future__ import annotations

import asyncio
import concurrent.futures
import contextvars
import inspect
import json
from collections.abc import Coroutine
from typing import Any, TypeVar
from urllib.parse import urljoin

T = TypeVar("T")

from app.core.config import settings
from app.core.logger import get_logger
from app.models.mcp_server import McpServer

logger = get_logger(__name__)


def _sse_client_kwargs() -> dict[str, Any]:
    """Timeouts explícitos. Solo pasa kwargs que el SDK instalado acepta."""
    from mcp.client.sse import sse_client

    params = inspect.signature(sse_client).parameters
    kwargs: dict[str, Any] = {}
    if "timeout" in params:
        kwargs["timeout"] = settings.MCP_SSE_CONNECT_TIMEOUT_S
    if "sse_read_timeout" in params:
        kwargs["sse_read_timeout"] = settings.MCP_SSE_READ_TIMEOUT_S
    return kwargs


def _run_async(coro: Coroutine[Any, Any, T]) -> T:
    """Ejecuta una coroutine desde handlers sync o async (FastAPI ya tiene event loop)."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        return executor.submit(contextvars.copy_context().run, asyncio.run, coro).result()


def _server_base_url(server: McpServer) -> str:
    scheme = "https" if server.tls else "http"
    host = server.host or "127.0.0.1"
    port = server.port or 80
    path = (server.path or "/sse").rstrip("/")
    if not path.startswith("/"):
        path = f"/{path}"
    return f"{scheme}://{host}:{port}{path}"


def _sse_url(server: McpServer) -> str:
    base = _server_base_url(server)
    if base.endswith("/sse"):
        return base
    return urljoin(base if base.endswith("/") else f"{base}/", "sse")


async def _call_tool_async(server: McpServer, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    from mcp.client.session import ClientSession
    from mcp.client.sse import sse_client

    url = _sse_url(server)
    async with sse_client(url, **_sse_client_kwargs()) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool_name, arguments)
            if result.isError:
                return {"ok": False, "error": result.content, "server": server.slug}
            text_parts = []
            for block in result.content:
                if hasattr(block, "text"):
                    text_parts.append(block.text)
            raw = "".join(text_parts).strip()
            try:
                payload = json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                payload = {"raw": raw}
            return {"ok": True, "server": server.slug, "tool": tool_name, "data": payload}


def call_mcp_tool(server: McpServer, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    try:
        return _run_async(_call_tool_async(server, tool_name, arguments))
    except Exception as exc:
        logger.warning(
            "Fallo invocación MCP",
            extra_data={"server": server.slug, "tool": tool_name, "error": str(exc)},
            exc_info=exc,
        )
        return {"ok": False, "error": str(exc), "server": server.slug, "tool": tool_name}


MCP_APP_MIME = "text/html;profile=mcp-app"


def tool_ui_resource_uri(tool: Any) -> str | None:
    """MCP Apps: ``_meta.ui.resourceUri`` (o el formato plano deprecado ``ui/resourceUri``).

    El SDK ≥1.10 expone ``tool.meta``; el 1.6 deja ``_meta`` en ``model_extra``.
    """
    meta = getattr(tool, "meta", None)
    if not isinstance(meta, dict):
        meta = (getattr(tool, "model_extra", None) or {}).get("_meta")
    if not isinstance(meta, dict):
        return None
    ui = meta.get("ui")
    uri = ui.get("resourceUri") if isinstance(ui, dict) else None
    uri = uri or meta.get("ui/resourceUri")
    if isinstance(uri, str) and uri.startswith("ui://"):
        return uri[:300]
    return None


async def _read_resource_async(server: McpServer, uri: str) -> dict[str, Any]:
    from mcp.client.session import ClientSession
    from mcp.client.sse import sse_client
    from pydantic import AnyUrl

    async with sse_client(_sse_url(server), **_sse_client_kwargs()) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.read_resource(AnyUrl(uri))
            for item in result.contents:
                text = getattr(item, "text", None)
                if text is None:
                    continue
                meta = getattr(item, "meta", None) or (getattr(item, "model_extra", None) or {}).get("_meta") or {}
                return {
                    "ok": True,
                    "uri": uri,
                    "mime_type": getattr(item, "mimeType", None) or MCP_APP_MIME,
                    "text": text,
                    "meta": meta if isinstance(meta, dict) else {},
                }
            return {"ok": False, "error": f"El recurso {uri} no tiene contenido de texto."}


def read_mcp_resource(server: McpServer, uri: str) -> dict[str, Any]:
    try:
        return _run_async(_read_resource_async(server, uri))
    except Exception as exc:
        logger.warning("Fallo leyendo recurso MCP", extra_data={"server": server.slug, "uri": uri}, exc_info=exc)
        return {"ok": False, "error": _format_mcp_error(exc)}


def _format_mcp_error(exc: BaseException) -> str:
    if isinstance(exc, BaseExceptionGroup):
        parts = [_format_mcp_error(e) for e in exc.exceptions]
        return "; ".join(p for p in parts if p) or str(exc)
    cause = exc.__cause__ or exc.__context__
    if cause and cause is not exc:
        detail = _format_mcp_error(cause)
        if detail and detail not in str(exc):
            return f"{exc}: {detail}"
    return str(exc)


async def ping_server_async(server: McpServer) -> dict[str, Any]:
    from mcp.client.session import ClientSession
    from mcp.client.sse import sse_client

    url = _sse_url(server)
    async with sse_client(url, **_sse_client_kwargs()) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            tool_items = [
                {
                    "name": t.name,
                    "description": (t.description or "").strip() or None,
                    "input_schema": getattr(t, "inputSchema", None) or getattr(t, "input_schema", None),
                    "ui_resource_uri": tool_ui_resource_uri(t),
                }
                for t in tools.tools
            ]
            return {
                "ok": True,
                "server": server.slug,
                "url": url,
                "tools": [t["name"] for t in tool_items],
                "tool_details": tool_items,
            }


def ping_server(server: McpServer) -> dict[str, Any]:
    try:
        return _run_async(ping_server_async(server))
    except Exception as exc:
        return {"ok": False, "server": server.slug, "error": _format_mcp_error(exc)}
