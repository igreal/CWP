"""Resolución de acceso a tools MCP según el rol del usuario."""
from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy.orm import Session, joinedload

from app.core.dependencies import is_platform_admin
from app.core.mcp_access import access_allows_tool
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool
from app.models.role import Role
from app.models.role_mcp_grant import RoleMcpGrant, RoleMcpToolGrant
from app.models.user import User


@dataclass
class UserToolAccess:
    admin_bypass: bool = False
    access_level_by_server: dict[str, str] = field(default_factory=dict)
    allowed_tool_ids: set[str] = field(default_factory=set)

    def is_tool_allowed(self, tool: McpTool, server: McpServer) -> bool:
        from app.core.mcp_governance import is_offered_to_model

        # Bypass de admin no salta lo no clasificado ni el legado: esas tools
        # no deben llegar al modelo hasta que alguien las clasifique.
        governance = getattr(tool, "governance", "")
        if not is_offered_to_model(governance):
            return False
        if self.admin_bypass:
            return True
        return access_allows_tool(
            self.access_level_by_server.get(server.slug),
            tool.id,
            self.allowed_tool_ids,
            governance=governance,
        )


def resolve_user_tool_access(db: Session, user: User | None) -> UserToolAccess:
    if user is None:
        return UserToolAccess()

    if is_platform_admin(db, user):
        return UserToolAccess(admin_bypass=True)

    if not user.role_id:
        return UserToolAccess()

    role = (
        db.query(Role)
        .options(joinedload(Role.mcp_grants).joinedload(RoleMcpGrant.mcp_server))
        .filter(Role.id == user.role_id)
        .first()
    )
    if not role:
        return UserToolAccess()

    access_by_server: dict[str, str] = {}
    for grant in role.mcp_grants or []:
        if grant.mcp_server:
            access_by_server[grant.mcp_server.slug] = grant.access_level

    allowed_tool_ids = {
        row.mcp_tool_id
        for row in db.query(RoleMcpToolGrant.mcp_tool_id).filter(RoleMcpToolGrant.role_id == role.id)
    }

    return UserToolAccess(
        admin_bypass=False,
        access_level_by_server=access_by_server,
        allowed_tool_ids=allowed_tool_ids,
    )
