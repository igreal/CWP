from datetime import datetime
import uuid

from sqlalchemy import Column, DateTime, ForeignKey, String, Unicode, UnicodeText
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.core.tenancy import TenantScoped
from app.core.db_types import GUID


class AuditEvent(TenantScoped, Base):
    __tablename__ = "audit_events"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    correlation_id = Column(String(80), nullable=False, index=True)
    actor_type = Column(String(16), nullable=False)
    actor_label = Column(Unicode(120), nullable=False)
    action = Column(Unicode(200), nullable=False)
    detail = Column(UnicodeText, nullable=True)
    result = Column(String(32), nullable=False, default="OK")
    session_id = Column(GUID(), ForeignKey("conversation_sessions.id"), nullable=True)
    user_id = Column(GUID(), ForeignKey("users.id"), nullable=True)
    agent_id = Column(GUID(), ForeignKey("agents.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    session = relationship("ConversationSession")
    user = relationship("User")
    agent = relationship("Agent")
