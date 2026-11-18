"""Niveles de acceso MCP por rol: por servidor y, en modo custom, por tool concreta."""

from __future__ import annotations

from app.core.mcp_governance import (
    GOVERNANCE_READ,
    is_offered_to_model,
    requires_explicit_grant,
)

MCP_ACCESS_NONE = "none"
MCP_ACCESS_ALL = "all"
MCP_ACCESS_FULL = "full"
MCP_ACCESS_CUSTOM = "custom"

MCP_ACCESS_LEVELS: tuple[str, ...] = (MCP_ACCESS_NONE, MCP_ACCESS_ALL, MCP_ACCESS_FULL, MCP_ACCESS_CUSTOM)

MCP_ACCESS_LABELS: dict[str, str] = {
    MCP_ACCESS_NONE: "Sin acceso",
    MCP_ACCESS_ALL: "Todas las de lectura",
    MCP_ACCESS_FULL: "Todas las tools",
    MCP_ACCESS_CUSTOM: "Personalizado",
}


def normalize_access_level(value: str | None, *, default: str = MCP_ACCESS_NONE) -> str:
    normalized = (value or default).strip().lower()
    if normalized not in MCP_ACCESS_LEVELS:
        return default
    return normalized


def access_allows_tool(
    access_level: str | None,
    tool_id: str,
    allowed_tool_ids: set[str],
    *,
    governance: str | None = GOVERNANCE_READ,
) -> bool:
    """Concede una tool según nivel de acceso y gobierno.

    «all» cubre solo lectura clasificada y «full» toda tool clasificada
    (para agentes con acceso total, p. ej. el Mini-yo). Sin «full», la
    escritura interna y el efecto externo exigen tool a tool
    (custom + id en la allowlist). Sin clasificar y legado no se conceden.
    """
    if not is_offered_to_model(governance):
        return False
    level = normalize_access_level(access_level)
    if level == MCP_ACCESS_FULL:
        return True
    if level == MCP_ACCESS_ALL:
        return not requires_explicit_grant(governance)
    if level == MCP_ACCESS_CUSTOM:
        return tool_id in allowed_tool_ids
    return False
