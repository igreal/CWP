from sqlalchemy import UniqueConstraint
from sqlalchemy import Boolean, Column, DateTime, Integer, String
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime

from app.core.database import Base
from app.core.tenancy import TenantScoped
from app.core.db_types import GUID


class McpServer(TenantScoped, Base):
    __tablename__ = "mcp_servers"
    __table_args__ = (UniqueConstraint("tenant_id", "slug", name="uq_mcp_servers_tenant_slug"),)

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    slug = Column(String(80), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    domain = Column(String(200), nullable=True)
    accent = Column(String(32), nullable=True)
    host = Column(String(200), nullable=True)
    port = Column(Integer, nullable=True)
    path = Column(String(200), nullable=True)
    tls = Column(Boolean, nullable=False, default=True)
    status = Column(String(32), nullable=False, default="activo")
    last_sync = Column(String(120), nullable=True)
    simulated = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    tools = relationship("McpTool", back_populates="server", cascade="all, delete-orphan")
    agent_grants = relationship("AgentMcpGrant", back_populates="mcp_server")
    role_grants = relationship("RoleMcpGrant", back_populates="mcp_server")