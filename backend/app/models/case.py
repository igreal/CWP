"""Orquestación entre agentes y personas: expedientes, pasos (delegaciones) y su línea de tiempo.

Un **expediente** es una unidad de trabajo con responsable humano. Cada **paso** es un encargo a
un puesto: un agente (digital worker), un puesto humano del organigrama o una persona concreta.
Los pasos forman un árbol: quien delega queda esperando a sus pasos hijos y retoma el trabajo
con sus resultados. Cada cosa que ocurre queda como **evento** en la línea de tiempo.
"""
import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Unicode, UnicodeText, UniqueConstraint
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.core.db_types import GUID, PortableJSON
from app.core.tenancy import TenantScoped, DepartmentScoped


def _uuid() -> str:
    return str(uuid.uuid4())


# Estados del expediente
CASE_OPEN = "abierto"          # recién creado, sin trabajo en marcha
CASE_ACTIVE = "en_curso"       # hay pasos trabajando o pendientes
CASE_WAITING = "esperando"     # necesita a una persona (revisión, paso humano o escalado)
CASE_DONE = "resuelto"
CASE_CANCELLED = "cancelado"
CASE_CLOSED = (CASE_DONE, CASE_CANCELLED)

# Estados de un paso
STEP_PENDING = "pendiente"          # listo para que lo atienda su puesto
STEP_RUNNING = "en_curso"           # un agente está trabajando
STEP_WAITING = "esperando"          # delegó y espera a sus pasos hijos
STEP_REVIEW = "en_revision"         # resultado de un agente pendiente de la persona responsable
STEP_DONE = "hecho"
STEP_REJECTED = "rechazado"         # no se pudo o no se aceptó
STEP_CANCELLED = "cancelado"
STEP_TERMINAL = (STEP_DONE, STEP_REJECTED, STEP_CANCELLED)


class Case(DepartmentScoped, TenantScoped, Base):
    __tablename__ = "cases"
    __table_args__ = (UniqueConstraint("tenant_id", "code", name="uq_cases_tenant_code"),)

    id = Column(GUID(), primary_key=True, default=_uuid)
    code = Column(String(32), nullable=False, index=True)
    title = Column(Unicode(300), nullable=False)
    description = Column(UnicodeText, nullable=True)
    status = Column(String(20), nullable=False, default=CASE_OPEN, index=True)
    priority = Column(String(12), nullable=False, default="normal")
    origin_kind = Column(String(20), nullable=False, default="persona")  # persona · agente · programada · correo · proceso
    origin_ref = Column(Unicode(300), nullable=True)
    owner_user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_by_user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_by_agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="SET NULL"), nullable=True)
    process_id = Column(GUID(), ForeignKey("org_processes.id", ondelete="SET NULL"), nullable=True)
    due_at = Column(DateTime, nullable=True)
    token_budget = Column(Integer, nullable=True)
    tokens_used = Column(Integer, nullable=False, default=0)
    result = Column(UnicodeText, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    closed_at = Column(DateTime, nullable=True)

    steps = relationship("CaseStep", back_populates="case", cascade="all, delete-orphan",
                         order_by="CaseStep.created_at")
    events = relationship("CaseEvent", back_populates="case", cascade="all, delete-orphan",
                          order_by="CaseEvent.created_at")


class CaseStep(TenantScoped, Base):
    __tablename__ = "case_steps"

    id = Column(GUID(), primary_key=True, default=_uuid)
    case_id = Column(GUID(), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    parent_step_id = Column(GUID(), ForeignKey("case_steps.id", ondelete="CASCADE"), nullable=True, index=True)
    depth = Column(Integer, nullable=False, default=0)
    # A quién se encarga (exactamente uno)
    assignee_agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="SET NULL"), nullable=True, index=True)
    assignee_position_id = Column(GUID(), ForeignKey("org_positions.id", ondelete="SET NULL"), nullable=True, index=True)
    assignee_user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    assignee_label = Column(Unicode(200), nullable=False, default="")
    # Qué se pide
    request = Column(UnicodeText, nullable=False)
    expected = Column(UnicodeText, nullable=True)
    due_at = Column(DateTime, nullable=True)
    # Quién lo pide
    requested_by_label = Column(Unicode(200), nullable=True)
    requested_by_agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="SET NULL"), nullable=True)
    requested_by_user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    # Estado y resultado
    status = Column(String(20), nullable=False, default=STEP_PENDING, index=True)
    result = Column(UnicodeText, nullable=True)
    error = Column(UnicodeText, nullable=True)
    attempts = Column(Integer, nullable=False, default=0)
    session_id = Column(GUID(), ForeignKey("conversation_sessions.id", ondelete="SET NULL"), nullable=True, index=True)
    # Humano en sombra
    review_required = Column(Boolean, nullable=False, default=False)
    reviewer_user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    review_decision = Column(String(20), nullable=True)   # aprobado · corregido · devuelto · rechazado
    review_note = Column(UnicodeText, nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    case = relationship("Case", back_populates="steps")


class CaseEvent(TenantScoped, Base):
    __tablename__ = "case_events"

    id = Column(GUID(), primary_key=True, default=_uuid)
    case_id = Column(GUID(), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    step_id = Column(GUID(), ForeignKey("case_steps.id", ondelete="SET NULL"), nullable=True, index=True)
    kind = Column(String(24), nullable=False)
    actor_kind = Column(String(12), nullable=False, default="sistema")  # persona · agente · sistema
    actor_label = Column(Unicode(200), nullable=False, default="Kiril")
    text = Column(UnicodeText, nullable=True)
    data = Column(PortableJSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    case = relationship("Case", back_populates="events")
