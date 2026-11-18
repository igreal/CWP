"""Uso LLM y catálogo de precios versionado (Centro de Mando)."""
from datetime import datetime
import uuid

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.core.tenancy import TenantScoped, DepartmentScoped
from app.core.db_types import GUID

LLM_SURFACE_CYCLE = "cycle"
LLM_SURFACE_CHAT = "chat"
LLM_SURFACES = (LLM_SURFACE_CYCLE, LLM_SURFACE_CHAT)


class LlmPriceVersion(Base):
    """Tarifa vigente para un deployment en un intervalo de tiempo."""

    __tablename__ = "llm_price_versions"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    deployment = Column(String(120), nullable=False, index=True)
    input_per_1m = Column(Numeric(14, 6), nullable=False)
    output_per_1m = Column(Numeric(14, 6), nullable=False)
    cached_per_1m = Column(Numeric(14, 6), nullable=True)
    currency = Column(String(3), nullable=False, default="USD")
    effective_from = Column(DateTime, nullable=False, default=datetime.utcnow)
    effective_to = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class LlmUsageEvent(DepartmentScoped, TenantScoped, Base):
    """Una llamada LLM (ciclo o chat). Fuente de verdad para consumo y coste."""

    __tablename__ = "llm_usage_events"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="SET NULL"), nullable=True, index=True)
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    surface = Column(String(16), nullable=False, index=True)
    run_id = Column(GUID(), ForeignKey("agent_runs.id", ondelete="SET NULL"), nullable=True, index=True)
    conversation_id = Column(
        GUID(), ForeignKey("conversation_sessions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    deployment = Column(String(120), nullable=True, index=True)
    response_model = Column(String(120), nullable=True)
    prompt_tokens = Column(Integer, nullable=False, default=0)
    completion_tokens = Column(Integer, nullable=False, default=0)
    total_tokens = Column(Integer, nullable=False, default=0)
    cached_tokens = Column(Integer, nullable=True)
    reasoning_tokens = Column(Integer, nullable=True)
    latency_ms = Column(Integer, nullable=False, default=0)
    finish_reason = Column(String(40), nullable=True)
    request_id = Column(String(120), nullable=True)
    estimated_cost = Column(Numeric(18, 8), nullable=True)
    cost_eur = Column(Numeric(18, 8), nullable=True)  # G10: tipo fijo USD→EUR por empresa
    currency = Column(String(3), nullable=True)
    price_version_id = Column(GUID(), ForeignKey("llm_price_versions.id", ondelete="SET NULL"), nullable=True)
    dry_run = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    agent = relationship("Agent", foreign_keys=[agent_id])
    user = relationship("User", foreign_keys=[user_id])
    price_version = relationship("LlmPriceVersion", foreign_keys=[price_version_id])
