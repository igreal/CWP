"""CWP10 · modelos de gobernanza (G4, G7, G8, G10, G12, G13, G17).

- ``tenant_governance``: la configuración de gobierno de cada empresa — gates
  opt-in, tipo fijo USD→EUR, umbral de risk_score, retención de evidencia,
  política de creación de agentes por usuarios.
- ``eval_dataset`` / ``eval_case`` / ``eval_run``: suites de evaluación y su
  resultado — alimentan el prerrequisito "eval superada" de los gates (G3/G13).
- ``instruction_ack``: lectura obligatoria de instrucciones por release (G8).
- ``agent_dependency``: grafo de dependencias entre agentes (G12).
- ``insight_snapshot``: predicciones materializadas por el worker (G7).
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Unicode, UnicodeText, UniqueConstraint

from app.core.database import Base
from app.core.db_types import GUID, PortableJSON
from app.core.tenancy import TenantScoped


class TenantGovernance(Base):
    """Configuración de gobierno por empresa (opt-in; 1:1 con tenants)."""

    __tablename__ = "tenant_governance"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(GUID(), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    # G1: gates opt-in por empresa
    gates_enabled = Column(Boolean, nullable=False, default=True)
    # G10: conversión fija USD→EUR por empresa
    eur_per_usd = Column(Float, nullable=False, default=0.92)
    # G9: umbral de bloqueo por risk_score (0.0–1.0)
    risk_threshold = Column(Float, nullable=False, default=0.70)
    # G4: retención de evidencia en días (30 por defecto en pruebas; máx. 2555 ≈ 7 años)
    evidence_retention_days = Column(Integer, nullable=False, default=30)
    # G17: si un usuario sin rol de creación puede crear agentes propios
    allow_user_agent_creation = Column(Boolean, nullable=False, default=True)
    # G5: observabilidad OTel opt-in por empresa
    otel_enabled = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class EvalDataset(TenantScoped, Base):
    """Suite de evaluación (G13): dataset + política (umbral, deployment, agente)."""

    __tablename__ = "eval_dataset"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=True, index=True)
    name = Column(Unicode(200), nullable=False)
    description = Column(UnicodeText, nullable=True)
    # política: {"threshold": 0.8, "deployment": "ollama:modelo", "judge": "substring|llm"}
    policy = Column(PortableJSON, nullable=False, default=dict)
    enabled = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class EvalCase(TenantScoped, Base):
    __tablename__ = "eval_case"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    dataset_id = Column(GUID(), ForeignKey("eval_dataset.id", ondelete="CASCADE"), nullable=False, index=True)
    input = Column(UnicodeText, nullable=False)
    expected = Column(UnicodeText, nullable=False)
    weight = Column(Float, nullable=False, default=1.0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class EvalRun(TenantScoped, Base):
    __tablename__ = "eval_run"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    dataset_id = Column(GUID(), ForeignKey("eval_dataset.id", ondelete="CASCADE"), nullable=False, index=True)
    release_id = Column(GUID(), ForeignKey("agent_release.id", ondelete="SET NULL"), nullable=True, index=True)
    score = Column(Float, nullable=False, default=0.0)       # 0.0–1.0
    passed = Column(Boolean, nullable=False, default=False)
    total = Column(Integer, nullable=False, default=0)
    passed_cases = Column(Integer, nullable=False, default=0)
    results = Column(PortableJSON, nullable=False, default=list)  # [{case_id, ok, actual}]
    ran_by = Column(String(24), nullable=False, default="user")   # user | worker | gate
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class InstructionAck(TenantScoped, Base):
    """Lectura forzada de instrucciones por release (G8)."""

    __tablename__ = "instruction_ack"
    __table_args__ = (
        UniqueConstraint("release_id", "subject_type", "subject_id", name="uq_instruction_ack"),
    )

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    release_id = Column(GUID(), ForeignKey("agent_release.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_type = Column(String(16), nullable=False)   # agent | user
    subject_id = Column(GUID(), nullable=False)
    acked_hash = Column(String(64), nullable=False)     # debe coincidir con release.instructions_hash
    acked_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class AgentDependency(TenantScoped, Base):
    """Grafo de dependencias entre agentes (G12): bus, MCP compartido, manual."""

    __tablename__ = "agent_dependency"
    __table_args__ = (
        UniqueConstraint("agent_id", "depends_on", "kind", name="uq_agent_dependency"),
    )

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    depends_on = Column(GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    kind = Column(String(16), nullable=False, default="bus")  # bus | mcp | manual
    detail = Column(Unicode(300), nullable=True)
    detected_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class InsightSnapshot(TenantScoped, Base):
    """Predicciones materializadas por el worker; MCP/API las exponen (G7)."""

    __tablename__ = "insight_snapshot"
    __table_args__ = (
        UniqueConstraint("agent_id", "kind", name="uq_insight_snapshot"),
    )

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    kind = Column(String(40), nullable=False)          # quota_forecast | risk_trend | anomaly | cost_forecast
    payload = Column(PortableJSON, nullable=False, default=dict)
    computed_at = Column(DateTime, default=datetime.utcnow, nullable=False)
