"""Ficheros adjuntos a una sesión de chat (mismo almacén que los ciclos)."""
from datetime import datetime
import uuid

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Unicode
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.core.tenancy import TenantScoped
from app.core.db_types import GUID


class ConversationFile(TenantScoped, Base):
    """Metadatos + hash; el binario vive en Blob bajo chat/{session_id}/{file_id}."""

    __tablename__ = "conversation_files"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(GUID(), ForeignKey("conversation_sessions.id"), nullable=False, index=True)
    filename = Column(Unicode(300), nullable=False)
    content_type = Column(String(150), nullable=False, default="application/octet-stream")
    size_bytes = Column(Integer, nullable=False, default=0)
    sha256 = Column(String(64), nullable=False, default="")
    origin = Column(String(10), nullable=False, default="persona")  # persona · agente
    uploaded_by = Column(GUID(), ForeignKey("users.id"), nullable=True)
    storage_ref = Column(String(300), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    session = relationship("ConversationSession", back_populates="files")
    uploader = relationship("User", foreign_keys=[uploaded_by])
