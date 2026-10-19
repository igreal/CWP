from sqlalchemy import UniqueConstraint
from sqlalchemy import Boolean, Column, DateTime, String, Table, ForeignKey, Unicode, UnicodeText
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime

from app.core.database import Base
from app.core.tenancy import TenantScoped, DepartmentScoped, _default_tenant_id
from app.core.db_types import GUID, PortableJSON

agent_skills = Table(
    "agent_skills",
    Base.metadata,
    Column("agent_id", GUID(), ForeignKey("agents.id"), primary_key=True),
    Column("skill_id", GUID(), ForeignKey("skills.id"), primary_key=True),
    Column("tenant_id", GUID(), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True, default=_default_tenant_id),
)

agent_knowledge = Table(
    "agent_knowledge",
    Base.metadata,
    Column("agent_id", GUID(), ForeignKey("agents.id"), primary_key=True),
    Column("knowledge_id", GUID(), ForeignKey("knowledge_docs.id"), primary_key=True),
    Column("tenant_id", GUID(), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True, default=_default_tenant_id),
)

skill_knowledge = Table(
    "skill_knowledge",
    Base.metadata,
    Column("skill_id", GUID(), ForeignKey("skills.id"), primary_key=True),
    Column("knowledge_id", GUID(), ForeignKey("knowledge_docs.id"), primary_key=True),
    Column("tenant_id", GUID(), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True, default=_default_tenant_id),
)


class Agent(DepartmentScoped, TenantScoped, Base):
    __tablename__ = "agents"
    __table_args__ = (UniqueConstraint("tenant_id", "department_id", "slug", name="uq_agents_dept_slug"),)

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    slug = Column(String(80), nullable=False, index=True)
    name = Column(Unicode(200), nullable=False)
    icon = Column(Unicode(16), nullable=True)
    type = Column(String(32), nullable=False, default="own")
    mode = Column(String(32), nullable=False, default="reactive")
    owner = Column(Unicode(200), nullable=True)
    owner_user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    alcance = Column(PortableJSON, nullable=False, default=list)
    status = Column(String(32), nullable=False, default="prototipo")
    enabled = Column(Boolean, nullable=False, default=True)
    mission = Column(UnicodeText, nullable=True)
    # Nombre del deployment Azure OpenAI; NULL = AZURE_OPENAI_DEPLOYMENT de plataforma.
    llm_deployment = Column(String(120), nullable=True)
    reglas = Column(PortableJSON, nullable=False, default=list)
    response_config = Column(PortableJSON, nullable=False, default=dict)
    trigger_config = Column(PortableJSON, nullable=True)
    checkpoint_config = Column(PortableJSON, nullable=True)
    routing_users = Column(PortableJSON, nullable=False, default=list)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    skills = relationship("Skill", secondary=agent_skills, back_populates="agents")
    knowledge_docs = relationship("KnowledgeDoc", secondary=agent_knowledge, back_populates="agents")
    knowledge_grants = relationship(
        "AgentKnowledgeGrant", back_populates="agent", cascade="all, delete-orphan"
    )
    mcp_grants = relationship("AgentMcpGrant", back_populates="agent", cascade="all, delete-orphan")
    mcp_tool_grants = relationship("AgentMcpToolGrant", back_populates="agent", cascade="all, delete-orphan")
    access_grants = relationship("AgentAccess", back_populates="agent", cascade="all, delete-orphan")


class AgentMcpGrant(TenantScoped, Base):
    __tablename__ = "agent_mcp_grants"

    agent_id = Column(GUID(), ForeignKey("agents.id"), primary_key=True)
    mcp_server_id = Column(GUID(), ForeignKey("mcp_servers.id"), primary_key=True)
    access_level = Column(String(32), nullable=False, default="all")

    agent = relationship("Agent", back_populates="mcp_grants")
    mcp_server = relationship("McpServer", back_populates="agent_grants")


class AgentMcpToolGrant(TenantScoped, Base):
    """Allowlist por tool; solo aplica cuando el grant del servidor es custom."""

    __tablename__ = "agent_mcp_tool_grants"

    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="CASCADE"), primary_key=True)
    mcp_tool_id = Column(
        GUID(),
        ForeignKey("mcp_tools.id", ondelete="CASCADE"),
        primary_key=True,
    )

    agent = relationship("Agent", back_populates="mcp_tool_grants")
    mcp_tool = relationship("McpTool")
