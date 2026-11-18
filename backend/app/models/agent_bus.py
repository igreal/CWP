"""CWP 3.2 · Mensajería entre agentes (bus supervisado) y bandeja de avisos al usuario.

**Bus**: los agentes dejan mensajes (documentos JSONB en PostgreSQL) para otros agentes, directos o
en un **canal** al que están suscritos los agentes que escuchan. PostgreSQL es la fuente de verdad
(durable, con RLS por empresa y auditable); Redis Streams solo despierta al despachador para que la
entrega sea inmediata. Las personas ven el tráfico y pueden pausar canales, exigir aprobación,
retener, editar, cancelar o reintentar mensajes.

**Avisos** (`agent_notices`): lo que un agente (o el sistema en su nombre) le dice a una persona:
avisos, problemas, dudas, fallos, trabajo terminado o acciones pendientes. Es la bandeja de Mi inbox.
"""
import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Unicode, UnicodeText, UniqueConstraint

from app.core.database import Base
from app.core.db_types import GUID, PortableJSON
from app.core.tenancy import TenantScoped, DepartmentRouted, DepartmentScoped


def _uuid() -> str:
    return str(uuid.uuid4())


# ─────────────────────────── estados de un mensaje ───────────────────────────
MSG_PENDING_APPROVAL = "pendiente_aprobacion"  # canal con aprobación: espera a una persona
MSG_HELD = "retenido"                          # retenido por una persona o por un guardarraíl
MSG_QUEUED = "en_cola"                         # listo para entregar
MSG_DELIVERING = "entregando"                  # el despachador lo está entregando
MSG_DELIVERED = "entregado"                    # todos los destinatarios lo han procesado
MSG_ERROR = "error"                            # algún destinatario falló tras los reintentos
MSG_CANCELLED = "cancelado"
MSG_EXPIRED = "caducado"
MSG_STATUSES = (MSG_PENDING_APPROVAL, MSG_HELD, MSG_QUEUED, MSG_DELIVERING, MSG_DELIVERED, MSG_ERROR,
                MSG_CANCELLED, MSG_EXPIRED)
MSG_OPEN = (MSG_PENDING_APPROVAL, MSG_HELD, MSG_QUEUED, MSG_DELIVERING)
MSG_EDITABLE = (MSG_PENDING_APPROVAL, MSG_HELD, MSG_QUEUED)

# Tipos de mensaje
MSG_KINDS = ("instruccion", "pregunta", "respuesta", "aviso", "evento")


class BusChannel(DepartmentScoped, TenantScoped, Base):
    """Canal (tema) del bus: los agentes suscritos escuchan lo que se publica en él."""

    __tablename__ = "agent_bus_channels"
    __table_args__ = (UniqueConstraint("tenant_id", "department_id", "slug", name="uq_bus_channels_dept_slug"),)

    id = Column(GUID(), primary_key=True, default=_uuid)
    slug = Column(String(80), nullable=False, index=True)
    name = Column(Unicode(200), nullable=False)
    description = Column(UnicodeText, nullable=True)
    # Slugs de los agentes que escuchan este canal.
    subscribers = Column(PortableJSON, nullable=False, default=list)
    requires_approval = Column(Boolean, nullable=False, default=False)
    paused = Column(Boolean, nullable=False, default=False)
    created_by_user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class BusMessage(DepartmentRouted, TenantScoped, Base):
    """Mensaje del bus. Las columnas sirven para filtrar; el documento completo vive en JSONB."""

    __tablename__ = "agent_bus_messages"
    __table_args__ = (UniqueConstraint("tenant_id", "code", name="uq_bus_messages_tenant_code"),)

    id = Column(GUID(), primary_key=True, default=_uuid)
    code = Column(String(24), nullable=False, index=True)  # MSG-000123: legible para personas y agentes
    channel = Column(String(80), nullable=True, index=True)  # vacío = mensaje directo
    sender_kind = Column(String(12), nullable=False)  # agente · persona · sistema
    sender_ref = Column(String(80), nullable=True, index=True)  # slug del agente o id de usuario
    sender_label = Column(Unicode(200), nullable=False)
    recipient = Column(String(80), nullable=True, index=True)  # slug del agente; vacío = suscriptores del canal
    kind = Column(String(16), nullable=False, default="instruccion")
    subject = Column(Unicode(300), nullable=True)
    body = Column(UnicodeText, nullable=False)
    data = Column(PortableJSON, nullable=True)
    thread_id = Column(String(40), nullable=False, index=True)
    reply_to_id = Column(GUID(), nullable=True, index=True)
    priority = Column(String(8), nullable=False, default="normal")
    status = Column(String(24), nullable=False, default=MSG_QUEUED, index=True)
    # [{agente, nombre, estado, sesion, resultado, error, intentos, en}]
    deliveries = Column(PortableJSON, nullable=False, default=list)
    hops = Column(Integer, nullable=False, default=0)
    attempts = Column(Integer, nullable=False, default=0)
    held_reason = Column(Unicode(400), nullable=True)
    # Acciones de supervisión: [{accion, por, en, nota, antes}]
    history = Column(PortableJSON, nullable=False, default=list)
    # Conversación del remitente (agente) desde la que se envió.
    sender_session_id = Column(GUID(), nullable=True)
    expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    delivered_at = Column(DateTime, nullable=True)


# ─────────────────────────── bandeja de avisos ───────────────────────────
NOTICE_KINDS = ("aviso", "problema", "duda", "fallo", "terminado", "accion", "respuesta")
NOTICE_SEVERITY = {
    "aviso": "info",
    "problema": "warning",
    "duda": "info",
    "fallo": "error",
    "terminado": "success",
    "accion": "warning",
    "respuesta": "info",
}


class AgentNotice(DepartmentScoped, TenantScoped, Base):
    """Aviso de un agente (o del sistema) a una persona: la bandeja de entrada de Mi inbox."""

    __tablename__ = "agent_notices"

    id = Column(GUID(), primary_key=True, default=_uuid)
    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="SET NULL"), nullable=True, index=True)
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    # Claves de routing (como inbox_items): «admin», «isabel»…
    routing = Column(PortableJSON, nullable=False, default=list)
    kind = Column(String(16), nullable=False, default="aviso", index=True)
    severity = Column(String(12), nullable=False, default="info")
    source = Column(String(12), nullable=False, default="agente")  # agente · sistema
    title = Column(Unicode(300), nullable=False)
    body = Column(UnicodeText, nullable=True)
    # A qué lleva el aviso: {"tipo": "ciclo|consulta|expediente|mensaje|tarea", "id": "…"}
    link = Column(PortableJSON, nullable=True)
    requires_reply = Column(Boolean, nullable=False, default=False)
    reply = Column(UnicodeText, nullable=True)
    replied_at = Column(DateTime, nullable=True)
    correlation_id = Column(String(80), nullable=True, index=True)
    # Evita duplicados del mismo hecho (p. ej. el mismo ciclo fallido).
    dedupe_key = Column(String(160), nullable=True, index=True)
    read_at = Column(DateTime, nullable=True)
    archived_at = Column(DateTime, nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
