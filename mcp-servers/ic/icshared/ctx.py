"""Contexto de empresa para los MCP de Argos.

En CWP 5 el backend inyecta el parámetro oculto ``cwp_ctx`` en las tools que lo
declaran ({"tenant", "tenant_id", "legacy", "google": {"token"}}) y elimina el
que intente enviar el modelo. Si existe el decorador oficial
(``mcp-servers/shared/tenant_ctx.py``) se usa; si no, este módulo ofrece uno
compatible para pruebas y despliegues sueltos.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

try:  # decorador oficial de CWP
    from shared.tenant_ctx import tenant_tool  # type: ignore

    OFICIAL = True
except Exception:  # pragma: no cover - depende del despliegue
    OFICIAL = False

    def tenant_tool(fn):  # type: ignore
        """Marca la tool como consciente de empresa (fallback)."""
        fn.__cwp_tenant_tool__ = True
        return fn


_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")


def data_root() -> Path:
    return Path(os.getenv("IC_DATA_ROOT", "/data/ic"))


def tenant_slug(cwp_ctx: dict[str, Any] | None) -> str:
    """Empresa en contexto; ``default`` en instalaciones de una sola empresa."""
    if not cwp_ctx or cwp_ctx.get("legacy") or not cwp_ctx.get("tenant"):
        return os.getenv("IC_DEFAULT_TENANT", "default")
    slug = str(cwp_ctx["tenant"]).lower()
    if not _SLUG.match(slug):
        raise ValueError("empresa no válida en el contexto")
    return slug


def tenant_dir(cwp_ctx: dict[str, Any] | None) -> Path:
    d = data_root() / "tenants" / tenant_slug(cwp_ctx)
    d.mkdir(parents=True, exist_ok=True)
    return d


def google_token(cwp_ctx: dict[str, Any] | None) -> str | None:
    return ((cwp_ctx or {}).get("google") or {}).get("token")
