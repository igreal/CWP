"""Ejecuciones de ciclo por agente (K1/K4/K6): run, pasos y aprobaciones."""
from datetime import datetime
import uuid

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Unicode, UnicodeText
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.core.tenancy import TenantScoped, DepartmentScoped
from app.core.db_types import GUID, PortableJSON

RUN_STATUS_RUNNING = "running"
RUN_STATUS_WAITING_INPUT = "waiting_input"
RUN_STATUS_WAITING_APPROVAL = "waiting_approval"
RUN_STATUS_SLEEPING = "sleeping"
# Detenido por una persona (para poder escribirle mientras trabajaba).
RUN_STATUS_PAUSED = "paused"
# El agente propone cerrar; una persona confirma, cancela, o vence el plazo.
RUN_STATUS_PENDING_CLOSE = "pending_close"
RUN_STATUS_ESCALATED = "escalated"
RUN_STATUS_FAILED = "failed"
RUN_STATUS_ABORTED = "aborted"
RUN_STATUS_COMPLETED = "completed"

RUN_ACTIVE_STATUSES = (
    RUN_STATUS_RUNNING,
    RUN_STATUS_WAITING_INPUT,
    RUN_STATUS_WAITING_APPROVAL,
    RUN_STATUS_SLEEPING,
    RUN_STATUS_PAUSED,
    RUN_STATUS_PENDING_CLOSE,
)
RUN_FINAL_STATUSES = (RUN_STATUS_COMPLETED, RUN_STATUS_ABORTED, RUN_STATUS_FAILED)


class AgentRun(DepartmentScoped, TenantScoped, Base):
    __tablename__ = "agent_runs"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id = Column(GUID(), ForeignKey("agents.id"), nullable=False, index=True)
    correlation_id = Column(String(80), nullable=False, index=True)
    status = Column(String(32), nullable=False, default=RUN_STATUS_RUNNING, index=True)
    # Pizarra persistida: datos aportados y payloads de aprobación, por clave.
    context = Column(PortableJSON, nullable=False, default=dict)
    # Qué espera el run y de quién (peticiones pendientes, aprobación en curso, motivo de espera).
    waiting_on = Column(PortableJSON, nullable=True)
    wake_at = Column(DateTime, nullable=True, index=True)
    turns_used = Column(Integer, nullable=False, default=0)
    max_turns = Column(Integer, nullable=False, default=30)
    # Modo prueba: las tools de efecto externo no se ejecutan, devuelven respuesta simulada.
    dry_run = Column(Boolean, nullable=False, default=False)
    # Parada pedida por una persona mientras el motor avanza: el bucle la ve
    # entre rondas y suspende en «paused» (no interrumpe la ronda en curso).
    stop_requested = Column(Boolean, nullable=False, default=False)
    # Lease de avance: solo quien posee el lock ejecuta resume(); expira si la réplica muere.
    lock_owner = Column(String(80), nullable=True)
    lock_expires_at = Column(DateTime, nullable=True)
    row_version = Column(Integer, nullable=False, default=0)
    summary = Column(UnicodeText, nullable=True)
    result = Column(PortableJSON, nullable=True)
    last_error = Column(UnicodeText, nullable=True)
    created_by = Column(GUID(), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    finished_at = Column(DateTime, nullable=True)

    agent = relationship("Agent", foreign_keys=[agent_id])
    creator = relationship("User", foreign_keys=[created_by])
    steps = relationship(
        "AgentRunStep",
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="AgentRunStep.seq",
    )
    approvals = relationship(
        "AgentRunApproval",
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="AgentRunApproval.created_at",
    )


class AgentRunStep(TenantScoped, Base):
    """Historial de decisiones del run: turnos LLM, tools, controles, eventos externos."""

    __tablename__ = "agent_run_steps"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id = Column(GUID(), ForeignKey("agent_runs.id"), nullable=False, index=True)
    seq = Column(Integer, nullable=False)
    kind = Column(String(32), nullable=False)  # llm_turn · tool_call · control · input · approval · resume · error · status · hito · user_message
    title = Column(Unicode(300), nullable=True)
    detail = Column(PortableJSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    run = relationship("AgentRun", back_populates="steps")


class AgentRunApproval(TenantScoped, Base):
    """Registro de dominio de una parada de aprobación: veredicto + payload."""

    __tablename__ = "agent_run_approvals"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id = Column(GUID(), ForeignKey("agent_runs.id"), nullable=False, index=True)
    key = Column(String(80), nullable=False)
    title = Column(Unicode(300), nullable=False)
    context_html = Column(UnicodeText, nullable=True)
    requested_to = Column(PortableJSON, nullable=False, default=list)
    status = Column(String(16), nullable=False, default="pending")  # pending · approved · rejected · cancelled
    verdict = Column(String(16), nullable=True)  # ok · no_ok
    payload = Column(PortableJSON, nullable=True)
    # Referencias a ficheros del ciclo adjuntados por el agente a esta parada
    # (lista de refs: file_id, nombre, sha256…). Sin descarga la aprobación es ciega.
    attachments = Column(PortableJSON, nullable=True)
    decided_by = Column(GUID(), ForeignKey("users.id"), nullable=True)
    decided_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    run = relationship("AgentRun", back_populates="approvals")
    decider = relationship("User", foreign_keys=[decided_by])


RUN_FILE_KINDS = ("aportacion", "producto", "evidencia")


class RunFile(TenantScoped, Base):
    """Registro de artefactos del ciclo (B1): metadatos + hash; el binario vive en Blob.

    Entradas (origin=persona: Excel del perímetro, adjuntos de paradas) y salidas
    (origin=agente: Excel de 3 pestañas, tubo, stock). El paquete documental no se
    custodia: se registra con storage_ref NULL y la evidencia es el sha256.
    """

    __tablename__ = "run_files"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id = Column(GUID(), ForeignKey("agent_runs.id"), nullable=False, index=True)
    # Clave bajo la que la referencia entra al contexto del run (si aplica).
    context_key = Column(String(80), nullable=True)
    filename = Column(Unicode(300), nullable=False)
    # Ruta de origen en la base de conocimiento (obtener_fichero_conocimiento).
    source_path = Column(Unicode(500), nullable=True)
    content_type = Column(String(150), nullable=False, default="application/octet-stream")
    size_bytes = Column(Integer, nullable=False, default=0)
    sha256 = Column(String(64), nullable=False)
    kind = Column(String(20), nullable=False, default="aportacion")  # aportacion · producto · evidencia
    origin = Column(String(10), nullable=False, default="persona")  # persona · agente
    # Paso del run en el que se generó (para artefactos del agente).
    step_seq = Column(Integer, nullable=True)
    uploaded_by = Column(GUID(), ForeignKey("users.id"), nullable=True)
    # Ruta del blob (runs/{run_id}/{file_id}); NULL si no se custodia el binario.
    storage_ref = Column(String(300), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    # La retención borra el blob y marca esto; los metadatos + sha256 se conservan.
    purged_at = Column(DateTime, nullable=True)

    run = relationship("AgentRun", backref="files")
    uploader = relationship("User", foreign_keys=[uploaded_by])
