"""Grants MCP por rol: reconciliación y defaults de roles de sistema."""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.logger import get_logger
from app.core.mcp_access import MCP_ACCESS_ALL, MCP_ACCESS_CUSTOM, MCP_ACCESS_NONE, normalize_access_level
from app.core.system_role_permissions import (
    SYSTEM_ROLE_AUDITOR,
    SYSTEM_ROLE_OPERADOR,
)
from app.models.mcp_server import McpServer
from app.models.role import Role
from app.models.role_mcp_grant import RoleMcpGrant, RoleMcpToolGrant

logger = get_logger(__name__)

# Servidores MCP locales con grant por defecto para los roles de sistema.
MCP_SERVER_SLUGS = ("utils",)

SYSTEM_ROLE_MCP_GRANTS: dict[str, dict[str, str]] = {
    SYSTEM_ROLE_OPERADOR: {slug: MCP_ACCESS_ALL for slug in MCP_SERVER_SLUGS},
    SYSTEM_ROLE_AUDITOR: {slug: MCP_ACCESS_NONE for slug in MCP_SERVER_SLUGS},
}


@dataclass
class RoleMcpGrantTarget:
    access_level: str
    # Solo relevante con access_level=custom; ignorado en none/all.
    tool_ids: set[str] | None = None


def apply_role_mcp_grants(
    db: Session,
    role: Role,
    targets_by_slug: dict[str, RoleMcpGrantTarget],
) -> bool:
    """Reconcilia grants de servidor y allowlist de tools de un rol. No hace commit."""
    if not targets_by_slug:
        return False

    servers = (
        db.query(McpServer)
        .filter(McpServer.slug.in_(targets_by_slug.keys()))
        .all()
    )
    server_by_slug = {s.slug: s for s in servers}
    grant_by_server_id = {g.mcp_server_id: g for g in role.mcp_grants or []}
    tool_grant_by_tool_id = {tg.mcp_tool_id: tg for tg in role.mcp_tool_grants or []}
    changed = False

    for slug, target in targets_by_slug.items():
        server = server_by_slug.get(slug)
        if not server:
            continue

        level = normalize_access_level(target.access_level)
        grant = grant_by_server_id.get(server.id)
        if grant is None:
            db.add(RoleMcpGrant(role_id=role.id, mcp_server_id=server.id, access_level=level))
            changed = True
        elif grant.access_level != level:
            grant.access_level = level
            changed = True

        server_tool_ids = {t.id for t in server.tools}
        desired_tool_ids = (target.tool_ids or set()) & server_tool_ids if level == MCP_ACCESS_CUSTOM else set()

        for tool_id in server_tool_ids:
            existing = tool_grant_by_tool_id.get(tool_id)
            if tool_id in desired_tool_ids and existing is None:
                db.add(RoleMcpToolGrant(role_id=role.id, mcp_tool_id=tool_id))
                changed = True
            elif tool_id not in desired_tool_ids and existing is not None:
                db.delete(existing)
                changed = True

    return changed


def ensure_system_role_mcp_grants(db: Session) -> None:
    changed_roles: list[str] = []

    for role_name, levels in SYSTEM_ROLE_MCP_GRANTS.items():
        role = db.query(Role).filter(Role.name == role_name).first()
        if not role:
            continue
        targets = {slug: RoleMcpGrantTarget(access_level=level) for slug, level in levels.items()}
        if apply_role_mcp_grants(db, role, targets):
            changed_roles.append(role_name)

    if changed_roles:
        db.commit()
        logger.info("Grants MCP de roles sincronizados", extra_data={"roles": changed_roles})
