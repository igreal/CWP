"""Contexto de empresa y departamento en los MCP compartidos (plataforma multiempresa).

CWP añade a cada llamada el argumento oculto ``cwp_ctx`` (JSON) cuando la tool lo
declara. El modelo nunca lo ve ni lo rellena: lo inyecta el backend.

    {"tenant": "acme", "tenant_id": "…", "dept": "…", "legacy": false,
     "google": {"token": "<access token>", "account": "info@acme.es"} | null}

Sin contexto (instalación de una sola empresa) los conectores funcionan como antes:
token.json, recursos.json y carpeta de ContaPlus en la raíz de sus volúmenes.
"""
from __future__ import annotations

import contextvars
import functools
import inspect
import json
import re
from collections.abc import Callable
from typing import Any

_ctx: contextvars.ContextVar[dict[str, Any] | None] = contextvars.ContextVar("cwp_mcp_ctx", default=None)
_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")


def current() -> dict[str, Any] | None:
    return _ctx.get()


def tenant_slug() -> str | None:
    """Slug de la empresa, o None si es la empresa heredada/instalación de una sola empresa."""
    c = _ctx.get()
    if not c or c.get("legacy"):
        return None
    slug = str(c.get("tenant") or "")
    return slug if _SLUG_RE.match(slug) else None


def department_id() -> str | None:
    """Id del departamento de la llamada, o None si falta o no es válido."""
    c = _ctx.get() or {}
    value = c.get("dept")
    return value.strip() if isinstance(value, str) and value.strip() else None


def google_token() -> str | None:
    c = _ctx.get() or {}
    g = c.get("google") or {}
    return g.get("token") or None


def _parse(raw: str) -> dict[str, Any] | None:
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def tenant_tool(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Añade el parámetro oculto ``cwp_ctx`` a una tool y fija el contexto durante la llamada."""
    sig = inspect.signature(fn)
    params = list(sig.parameters.values())
    params.append(inspect.Parameter("cwp_ctx", inspect.Parameter.POSITIONAL_OR_KEYWORD, default="", annotation=str))

    @functools.wraps(fn)
    def wrapper(*args: Any, cwp_ctx: str = "", **kwargs: Any) -> Any:
        token = _ctx.set(_parse(cwp_ctx))
        try:
            return fn(*args, **kwargs)
        finally:
            _ctx.reset(token)

    wrapper.__signature__ = sig.replace(parameters=params)  # type: ignore[attr-defined]
    wrapper.__annotations__ = {**getattr(fn, "__annotations__", {}), "cwp_ctx": str}
    return wrapper


def section(name: str) -> dict[str, Any] | None:
    """Bloque del contexto inyectado por CWP (``m365``, ``jira``…), o None."""
    c = _ctx.get() or {}
    value = c.get(name)
    return value if isinstance(value, dict) else None


def field(name: str) -> str | None:
    """Valor simple del contexto inyectado (``dept``, ``agente``…)."""
    c = _ctx.get() or {}
    v = c.get(name)
    return v if isinstance(v, str) and v else None
