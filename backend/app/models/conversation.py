from datetime import datetime
import uuid

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, String, UnicodeText
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.core.tenancy import TenantScoped, DepartmentScoped
from app.core.db_types import GUID, PortableJSON
from app.models.conversation_file import ConversationFile  # noqa: F401


class ConversationSession(DepartmentScoped, TenantScoped, Base):
    __tablename__ = "conversation_sessions"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    correlation_id = Column(String(80), unique=True, nullable=False, index=True)
    user_id = Column(GUID(), ForeignKey("users.id"), nullable=False, index=True)
    agent_id = Column(GUID(), ForeignKey("agents.id"), nullable=False)
    status = Column(String(32), nullable=False, default="new")
    asset_ctx = Column(String(200), nullable=True)
    search_ctx = Column(PortableJSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    user = relationship("User")
    agent = relationship("Agent")
    messages = relationship(
        "ConversationMessage",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="ConversationMessage.created_at",
    )
    files = relationship(
        "ConversationFile",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="ConversationFile.created_at",
    )


class ConversationMessage(TenantScoped, Base):
    __tablename__ = "conversation_messages"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(GUID(), ForeignKey("conversation_sessions.id"), nullable=False, index=True)
    role = Column(String(16), nullable=False)
    content_html = Column(UnicodeText, nullable=False)
    content_blocks = Column(PortableJSON, nullable=False, default=list)
    trace = Column(PortableJSON, nullable=True)
    out_scope = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    session = relationship("ConversationSession", back_populates="messages")
