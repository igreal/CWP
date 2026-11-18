"""Multiempresa y comercialización: empresas, membresías, planes, proveedores LLM,
integraciones por empresa y eventos de facturación."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Unicode, UnicodeText, UniqueConstraint
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.core.db_types import GUID, PortableJSON
from app.core.tenancy import TenantScoped

# Estados de una empresa
TENANT_TRIAL = "trial"
TENANT_ACTIVE = "active"
TENANT_PAST_DUE = "past_due"
TENANT_SUSPENDED = "suspended"
TENANT_CANCELLED = "cancelled"
TENANT_PENDING = "pending_payment"
TENANT_STATUSES = (TENANT_PENDING, TENANT_TRIAL, TENANT_ACTIVE, TENANT_PAST_DUE, TENANT_SUSPENDED, TENANT_CANCELLED)
TENANT_USABLE = (TENANT_TRIAL, TENANT_ACTIVE, TENANT_PAST_DUE)


def _uid() -> str:
    return str(uuid.uuid4())


class Plan(Base):
    """Plan comercial: precio (Stripe), límites y modelos de IA permitidos."""

    __tablename__ = "plans"

    id = Column(GUID(), primary_key=True, default=_uid)
    code = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(Unicode(120), nullable=False)
    description = Column(UnicodeText, nullable=True)
    price_month_cents = Column(Integer, nullable=False, default=0)
    currency = Column(String(3), nullable=False, default="EUR")
    stripe_price_id = Column(String(120), nullable=True)
    trial_days = Column(Integer, nullable=False, default=14)
    max_users = Column(Integer, nullable=True)           # None = sin límite
    max_agents = Column(Integer, nullable=True)
    monthly_tokens = Column(Integer, nullable=True)      # tokens LLM/mes (entrada+salida)
    allowed_models = Column(PortableJSON, nullable=False, default=list)  # ["proveedor:modelo" | "proveedor:*" | "*"]
    features = Column(PortableJSON, nullable=False, default=dict)
    is_public = Column(Boolean, nullable=False, default=True)
    active = Column(Boolean, nullable=False, default=True)
    sort_order = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class Tenant(Base):
    """Empresa cliente. Se identifica por subdominio (slug)."""

    __tablename__ = "tenants"

    id = Column(GUID(), primary_key=True, default=_uid)
    slug = Column(String(63), unique=True, nullable=False, index=True)
    name = Column(Unicode(200), nullable=False)
    status = Column(String(20), nullable=False, default=TENANT_TRIAL, index=True)
    plan_id = Column(GUID(), ForeignKey("plans.id", ondelete="SET NULL"), nullable=True)
    trial_ends_at = Column(DateTime, nullable=True)
    # Suscripción (Stripe)
    stripe_customer_id = Column(String(120), nullable=True, index=True)
    stripe_subscription_id = Column(String(120), nullable=True, index=True)
    subscription_status = Column(String(40), nullable=True)
    current_period_end = Column(DateTime, nullable=True)
    # IA: modelo por defecto de la empresa («proveedor:modelo»), dentro de lo que permite el plan
    llm_default = Column(String(160), nullable=True)
    settings = Column(PortableJSON, nullable=False, default=dict)
    owner_user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    # CWP 5.0 · identidad visual de la empresa (logo como data URL acotada) y color de marca
    logo = Column(UnicodeText, nullable=True)
    brand_color = Column(String(9), nullable=True)
    # CWP 5.0 · cuotas del runtime 24/7 (None = valor por defecto de la plataforma)
    max_concurrent_agents = Column(Integer, nullable=True)
    daily_llm_budget_cents = Column(Integer, nullable=True)
    agents_paused = Column(Boolean, nullable=False, default=False)
    paused_reason = Column(Unicode(300), nullable=True)
    paused_until = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    plan = relationship("Plan")
    memberships = relationship("TenantMembership", back_populates="tenant", cascade="all, delete-orphan")


class TenantMembership(Base):
    """Pertenencia de un usuario a una empresa, con su rol en ella.

    No es TenantScoped a propósito: el login necesita ver las empresas de un usuario.
    El código filtra siempre por tenant_id de forma explícita.
    """

    __tablename__ = "tenant_memberships"
    __table_args__ = (UniqueConstraint("tenant_id", "user_id", name="uq_tenant_membership"),)

    id = Column(GUID(), primary_key=True, default=_uid)
    tenant_id = Column(GUID(), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role_id = Column(GUID(), ForeignKey("roles.id", ondelete="SET NULL"), nullable=True)
    is_owner = Column(Boolean, nullable=False, default=False)
    # CWP 5.0 · un único departamento por persona y nivel de administración:
    # company_admin (conocimiento general y usuarios) · dept_admin (sus agentes) · user
    department_id = Column(GUID(), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True)
    level = Column(String(20), nullable=False, default="user")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    tenant = relationship("Tenant", back_populates="memberships")
    user = relationship("User", foreign_keys=[user_id])
    role = relationship("Role", foreign_keys=[role_id])


class LlmProvider(Base):
    """Proveedor de IA de la plataforma (claves de la plataforma, cifradas).

    kind: openai (cualquier API OpenAI-compatible: OpenAI, Qwen/DashScope, Gemini,
    Anthropic, Mistral, DeepSeek, vLLM, Ollama…) | azure (Azure OpenAI).
    models: [{"id": "gpt-4.1-mini", "label": "...", "input_per_1m": 0.4, "output_per_1m": 1.6}]
    """

    __tablename__ = "llm_providers"

    id = Column(GUID(), primary_key=True, default=_uid)
    slug = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(Unicode(120), nullable=False)
    kind = Column(String(20), nullable=False, default="openai")
    preset = Column(String(40), nullable=True)
    base_url = Column(String(400), nullable=True)
    api_key_enc = Column(UnicodeText, nullable=True)
    api_version = Column(String(40), nullable=True)
    models = Column(PortableJSON, nullable=False, default=list)
    extra = Column(PortableJSON, nullable=False, default=dict)
    enabled = Column(Boolean, nullable=False, default=True)
    is_default = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class TenantIntegration(TenantScoped, Base):
    """Credenciales de una empresa para un servicio externo (Google…), cifradas."""

    __tablename__ = "tenant_integrations"
    __table_args__ = (UniqueConstraint("tenant_id", "provider", name="uq_tenant_integration"),)

    id = Column(GUID(), primary_key=True, default=_uid)
    provider = Column(String(40), nullable=False)
    status = Column(String(20), nullable=False, default="conectado")
    account = Column(Unicode(255), nullable=True)
    data_enc = Column(UnicodeText, nullable=True)
    meta = Column(PortableJSON, nullable=False, default=dict)
    connected_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class TenantLlmSubscription(TenantScoped, Base):
    """Suscripción de IA contratada por la empresa (su API key propia).

    La empresa puede tener varias (p. ej. OpenAI + Gemini); el router de modelos
    elige entre ellas por tipo de tarea, coste y telemetría real de uso.
    ``api_key_enc`` se cifra igual que las integraciones (Fernet de la plataforma).
    """

    __tablename__ = "tenant_llm_subscriptions"
    __table_args__ = (
        UniqueConstraint("tenant_id", "provider", name="uq_tenant_llm_sub_provider"),
    )

    id = Column(GUID(), primary_key=True, default=_uid)
    provider = Column(String(40), nullable=False)          # openai | gemini | qwen | local | ...
    name = Column(Unicode(120), nullable=False)            # «OpenAI producción»
    api_key_enc = Column(UnicodeText, nullable=True)       # cifrada; None = usa clave de plataforma
    base_url = Column(String(300), nullable=True)          # override opcional
    models = Column(PortableJSON, nullable=False, default=list)  # ["gpt-4.1-mini", ...]
    priority = Column(Integer, nullable=False, default=0)  # mayor = preferida en el ranking
    is_active = Column(Boolean, nullable=False, default=True)
    monthly_budget_cents = Column(Integer, nullable=True)  # None = sin tope propio
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class BillingEvent(Base):
    """Eventos de Stripe procesados (idempotencia y auditoría de cobros)."""

    __tablename__ = "billing_events"

    id = Column(GUID(), primary_key=True, default=_uid)
    stripe_event_id = Column(String(120), unique=True, nullable=False, index=True)
    type = Column(String(80), nullable=False)
    tenant_id = Column(GUID(), ForeignKey("tenants.id", ondelete="SET NULL"), nullable=True, index=True)
    payload = Column(PortableJSON, nullable=False, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
