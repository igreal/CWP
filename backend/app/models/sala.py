"""CWP10 · Sala de discusión: un chat con un enjambre de agentes y un documento vivo.

Una sala es una ``ConversationSession`` normal cuyo agente de cabecera es el **moderador**:
la persona habla con él en el chat y el resto del enjambre delibera en un **canal del bus**
propio de la sala (``sala-xxxxxxxx``). El resultado es un artefacto del lienzo que todos
—persona y agentes— coeditan con versionado por autor.
"""
import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, String, Unicode

from app.core.database import Base
from app.core.db_types import GUID, PortableJSON
from app.core.tenancy import DepartmentScoped, TenantScoped

ROOM_OPEN = "abierta"
ROOM_CLOSED = "cerrada"

EDIT_MODES = ("propuestas", "libre")


class DiscussionRoom(TenantScoped, DepartmentScoped, Base):
    __tablename__ = "discussion_rooms"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(
        GUID(), ForeignKey("conversation_sessions.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    channel_slug = Column(String(80), nullable=False, index=True)
    doc_artifact_id = Column(
        GUID(), ForeignKey("workspace_artifacts.id", ondelete="SET NULL"), nullable=True
    )
    moderador_slug = Column(String(80), nullable=False)
    # [{slug, nombre, icono, rol, activo}] — el moderador va incluido con rol «moderador»
    miembros = Column(PortableJSON, nullable=False, default=list)
    # propuestas: los miembros proponen y el moderador integra · libre: cada miembro edita el documento
    modo_edicion = Column(String(16), nullable=False, default="propuestas")
    status = Column(String(16), nullable=False, default=ROOM_OPEN)
    titulo = Column(Unicode(200), nullable=True)
    created_by_user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
