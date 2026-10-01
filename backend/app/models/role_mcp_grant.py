from sqlalchemy import Column, ForeignKey, String
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.core.tenancy import TenantScoped
from app.core.db_types import GUID


class RoleMcpGrant(TenantScoped, Base):
    """Acceso de un rol a un servidor MCP: none (sin acceso), all (todas las tools) o custom (allowlist)."""

    __tablename__ = "role_mcp_grants"

    role_id = Column(GUID(), ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    mcp_server_id = Column(
        GUID(),
        ForeignKey("mcp_servers.id", ondelete="CASCADE"),
        primary_key=True,
    )
    access_level = Column(String(16), nullable=False, default="none")

    role = relationship("Role", back_populates="mcp_grants")
    mcp_server = relationship("McpServer", back_populates="role_grants")


class RoleMcpToolGrant(TenantScoped, Base):
    """Allowlist por tool concreta; solo aplica cuando el grant del servidor es custom."""

    __tablename__ = "role_mcp_tool_grants"

    role_id = Column(GUID(), ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    mcp_tool_id = Column(
        GUID(),
        ForeignKey("mcp_tools.id", ondelete="CASCADE"),
        primary_key=True,
    )

    role = relationship("Role", back_populates="mcp_tool_grants")
    mcp_tool = relationship("McpTool")
