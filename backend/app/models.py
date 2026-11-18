"""Modelo de dominio CWP10 (RF-DOM). BD limpia: sin seeds ni datos demo."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (Boolean, Column, DateTime, Float, ForeignKey, Integer,
                        JSON, Numeric, String, Text, UniqueConstraint)
from sqlalchemy.orm import relationship

from app.db import Base


def gid() -> str:
    return str(uuid.uuid4())


# ---------------------------------------------------------------- organización
class Tenant(Base):
    __tablename__ = "tenants"
    id = Column(String(36), primary_key=True, default=gid)
    slug = Column(String(80), nullable=False, unique=True)
    name = Column(String(200), nullable=False)
    # Config por empresa (decisiones tomadas)
    gates_enabled = Column(Boolean, nullable=False, default=True)     # gates opt-in
    user_can_create_agents = Column(Boolean, nullable=False, default=True)
    usd_eur_rate = Column(Numeric(10, 4), nullable=False, default=0.92)  # fijo por empresa
    risk_score_threshold = Column(Float, nullable=False, default=0.8)    # umbral bloqueo
    evidence_retention_days = Column(Integer, nullable=False, default=30)  # 1 mes..7 años
    gate_escalation_days = Column(Integer, nullable=False, default=5)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class Department(Base):
    __tablename__ = "departments"
    id = Column(String(36), primary_key=True, default=gid)
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    name = Column(String(200), nullable=False)
    accent = Column(String(7), nullable=True)  # color propio sobre la base
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


PROFILE_ADMIN = "admin"      # plataforma: permisos, integraciones, costes
PROFILE_KEYUSER = "keyuser"  # crea agentes, asigna a su equipo, costes equipo, firma 1ª línea
PROFILE_USER = "user"        # ejecuta agentes, ve su consumo
PROFILES = (PROFILE_ADMIN, PROFILE_KEYUSER, PROFILE_USER)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("tenant_id", "email", name="uq_user_tenant_email"),)
    id = Column(String(36), primary_key=True, default=gid)
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    department_id = Column(String(36), ForeignKey("departments.id", ondelete="SET NULL"))
    manager_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"))  # jerarquía
    email = Column(String(320), nullable=False)
    name = Column(String(200), nullable=False)
    password_hash = Column(String(255), nullable=False)
    profile = Column(String(16), nullable=False, default=PROFILE_USER)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


# ---------------------------------------------------------------- agentes
STAGES = ("definicion", "analisis", "diseno", "pruebas", "despliegue", "retirado")

RISK_MINIMO, RISK_LIMITADO, RISK_ALTO, RISK_INACEPTABLE = (
    "minimo", "limitado", "alto", "inaceptable")
RISK_LEVELS = (RISK_MINIMO, RISK_LIMITADO, RISK_ALTO, RISK_INACEPTABLE)


class AgentArchetype(Base):
    """RF-ARQ: punto de partida del ciclo de vida (checklist preconfigurado)."""
    __tablename__ = "agent_archetypes"
    id = Column(String(36), primary_key=True, default=gid)
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    name = Column(String(120), nullable=False)
    description = Column(Text, nullable=True)
    base_instructions = Column(Text, nullable=True)
    default_risk_level = Column(String(16), nullable=False, default=RISK_MINIMO)
    required_evals = Column(JSON, nullable=False, default=list)
    signature_lines = Column(JSON, nullable=False, default=lambda: ["negocio"])


class Agent(Base):
    __tablename__ = "agents"
    id = Column(String(36), primary_key=True, default=gid)
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    department_id = Column(String(36), ForeignKey("departments.id", ondelete="SET NULL"))
    owner_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), index=True)
    archetype_id = Column(String(36), ForeignKey("agent_archetypes.id", ondelete="SET NULL"))
    slug = Column(String(80), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    mission = Column(Text, nullable=True)
    stage = Column(String(16), nullable=False, default="definicion", index=True)
    risk_level = Column(String(16), nullable=False, default=RISK_MINIMO)
    risk_justification = Column(Text, nullable=True)
    risk_score = Column(Float, nullable=False, default=0.0)
    instructions_ack = Column(String(64), nullable=True)  # hash de la release leída
    blocked = Column(Boolean, nullable=False, default=False)  # risk_score > umbral
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    releases = relationship("AgentRelease", back_populates="agent")


class AgentDelegation(Base):
    """RF-PERF: qué humano puede ejecutar/supervisar/editar cada agente."""
    __tablename__ = "agent_delegations"
    __table_args__ = (UniqueConstraint("agent_id", "user_id", name="uq_delegation"),)
    id = Column(String(36), primary_key=True, default=gid)
    agent_id = Column(String(36), ForeignKey("agents.id", ondelete="CASCADE"), index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    permission = Column(String(16), nullable=False, default="ejecutar")  # ejecutar|supervisar|editar


# ---------------------------------------------------------------- versionado + lifecycle
class AgentRelease(Base):
    """RF-VER: pin de todo lo que define el comportamiento del agente."""
    __tablename__ = "agent_releases"
    __table_args__ = (UniqueConstraint("agent_id", "version", name="uq_release_version"),)
    id = Column(String(36), primary_key=True, default=gid)
    agent_id = Column(String(36), ForeignKey("agents.id", ondelete="CASCADE"), index=True)
    version = Column(String(20), nullable=False)
    parent_release_id = Column(String(36), ForeignKey("agent_releases.id"))
    snapshot = Column(JSON, nullable=False, default=dict)   # misión, reglas, config, grants
    skills_version = Column(JSON, nullable=False, default=dict)     # {skill_id: v}
    knowledge_version = Column(JSON, nullable=False, default=dict)  # {doc_id: v}
    mcp_version = Column(JSON, nullable=False, default=dict)        # {slug: v}
    instructions_hash = Column(String(64), nullable=False)
    state = Column(String(16), nullable=False, default="draft")  # draft|active|retired|blocked
    created_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    agent = relationship("Agent", back_populates="releases")


GATE_PENDIENTE, GATE_CUMPLIDO, GATE_FIRMADO, GATE_RECHAZADO = (
    "pendiente", "cumplido", "firmado", "rechazado")


class ReleaseGate(Base):
    """RF-LIFE: punto de parada de la promoción con prerrequisitos verificados."""
    __tablename__ = "release_gates"
    id = Column(String(36), primary_key=True, default=gid)
    release_id = Column(String(36), ForeignKey("agent_releases.id"), index=True)
    agent_id = Column(String(36), ForeignKey("agents.id"), index=True)
    from_stage = Column(String(16), nullable=False)
    to_stage = Column(String(16), nullable=False)
    prereqs = Column(JSON, nullable=False, default=list)   # [{key,label,ok,detail}]
    state = Column(String(16), nullable=False, default=GATE_PENDIENTE)
    required_lines = Column(JSON, nullable=False, default=lambda: ["negocio"])
    due_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    signatures = relationship("ReleaseSignature", back_populates="gate")


class ReleaseSignature(Base):
    __tablename__ = "release_signatures"
    id = Column(String(36), primary_key=True, default=gid)
    gate_id = Column(String(36), ForeignKey("release_gates.id"), index=True)
    user_id = Column(String(36), ForeignKey("users.id"), index=True)
    line = Column(String(16), nullable=False)  # negocio|cumplimiento|auditoria
    verdict = Column(String(8), nullable=False)  # ok|no_ok
    comment = Column(Text, nullable=False)     # obligatorio
    ip = Column(String(45), nullable=True)
    decided_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    gate = relationship("ReleaseGate", back_populates="signatures")


# ---------------------------------------------------------------- skills / conocimiento / MCP
class Skill(Base):
    __tablename__ = "skills"
    id = Column(String(36), primary_key=True, default=gid)
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    slug = Column(String(80), nullable=False)
    name = Column(String(200), nullable=False)
    body = Column(Text, nullable=True)
    version = Column(Integer, nullable=False, default=1)
    done_when = Column(Text, nullable=True)


class KnowledgeDoc(Base):
    __tablename__ = "knowledge_docs"
    id = Column(String(36), primary_key=True, default=gid)
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    slug = Column(String(80), nullable=False)
    title = Column(String(300), nullable=False)
    body = Column(Text, nullable=True)
    version = Column(Integer, nullable=False, default=1)


class AgentSkill(Base):
    __tablename__ = "agent_skills"
    agent_id = Column(String(36), ForeignKey("agents.id"), primary_key=True)
    skill_id = Column(String(36), ForeignKey("skills.id"), primary_key=True)


class AgentKnowledge(Base):
    __tablename__ = "agent_knowledge"
    agent_id = Column(String(36), ForeignKey("agents.id"), primary_key=True)
    doc_id = Column(String(36), ForeignKey("knowledge_docs.id"), primary_key=True)


class McpServer(Base):
    __tablename__ = "mcp_servers"
    id = Column(String(36), primary_key=True, default=gid)
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    slug = Column(String(80), nullable=False)
    name = Column(String(120), nullable=False)
    url = Column(String(500), nullable=True)
    version = Column(Integer, nullable=False, default=1)
    config_hash = Column(String(64), nullable=True)
    status = Column(String(16), nullable=False, default="activo")


MCP_ACCESS = ("none", "all", "full", "custom")


class AgentMcpGrant(Base):
    __tablename__ = "agent_mcp_grants"
    agent_id = Column(String(36), ForeignKey("agents.id"), primary_key=True)
    mcp_server_id = Column(String(36), ForeignKey("mcp_servers.id"), primary_key=True)
    access_level = Column(String(16), nullable=False, default="all")
    tool_allowlist = Column(JSON, nullable=True)  # solo si custom


# ---------------------------------------------------------------- coste y evidencia
class LlmUsageEvent(Base):
    """RF-COST: fuente de verdad tokens + €."""
    __tablename__ = "llm_usage_events"
    id = Column(String(36), primary_key=True, default=gid)
    tenant_id = Column(String(36), ForeignKey("tenants.id"), index=True)
    agent_id = Column(String(36), ForeignKey("agents.id"), index=True)
    user_id = Column(String(36), ForeignKey("users.id"), index=True)
    surface = Column(String(16), nullable=False, default="chat")  # chat|cycle|eval
    deployment = Column(String(120), nullable=True)
    prompt_tokens = Column(Integer, nullable=False, default=0)
    completion_tokens = Column(Integer, nullable=False, default=0)
    total_tokens = Column(Integer, nullable=False, default=0)
    cost_eur = Column(Numeric(14, 6), nullable=False, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id = Column(String(36), primary_key=True, default=gid)
    tenant_id = Column(String(36), ForeignKey("tenants.id"), index=True)
    correlation_id = Column(String(80), nullable=False, index=True)
    actor_type = Column(String(16), nullable=False)   # humano|agente|sistema
    actor_label = Column(String(120), nullable=False)
    action = Column(String(200), nullable=False)
    detail = Column(Text, nullable=True)
    result = Column(String(32), nullable=False, default="OK")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)


class Incident(Base):
    __tablename__ = "incidents"
    id = Column(String(36), primary_key=True, default=gid)
    tenant_id = Column(String(36), ForeignKey("tenants.id"), index=True)
    agent_id = Column(String(36), ForeignKey("agents.id"), index=True)
    severity = Column(String(16), nullable=False, default="medio")  # critico|alto|medio|bajo
    title = Column(String(300), nullable=False)
    owner_user_id = Column(String(36), ForeignKey("users.id"))
    regulatory_deadline = Column(DateTime, nullable=True)
    state = Column(String(16), nullable=False, default="abierto")  # abierto|cerrado
    closed_by = Column(String(36), ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class SecretRef(Base):
    """RF-VAULT: solo referencias; el valor vive en el provider."""
    __tablename__ = "secret_refs"
    id = Column(String(36), primary_key=True, default=gid)
    tenant_id = Column(String(36), ForeignKey("tenants.id"), index=True)
    scope = Column(String(16), nullable=False, default="empresa")  # plataforma|empresa|departamento|agente
    name = Column(String(120), nullable=False)
    ref = Column(String(300), nullable=False)  # vault://{tenant}/{name}@v{n}
    rotate_after = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
