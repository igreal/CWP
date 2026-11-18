from sqlalchemy import UniqueConstraint
from datetime import datetime
import uuid

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, String, Unicode, UnicodeText
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.core.tenancy import TenantScoped, DepartmentScoped
from app.core.db_types import GUID, PortableJSON


class InboxItem(DepartmentScoped, TenantScoped, Base):
    __tablename__ = "inbox_items"
    __table_args__ = (UniqueConstraint("tenant_id", "slug", name="uq_inbox_items_tenant_slug"),)

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    slug = Column(String(80), nullable=False, index=True)
    item_type = Column(String(32), nullable=False)
    agent_id = Column(GUID(), ForeignKey("agents.id"), nullable=True)
    icon = Column(Unicode(16), nullable=True)
    icon_class = Column(String(32), nullable=True)
    title = Column(Unicode(300), nullable=False)
    description = Column(UnicodeText, nullable=True)
    when_label = Column(Unicode(80), nullable=True)
    correlation_id = Column(String(80), nullable=False, index=True)
    routing_users = Column(PortableJSON, nullable=False, default=list)
    process_status = Column(String(32), nullable=True)
    resolved = Column(Boolean, nullable=False, default=False)
    scope = Column(PortableJSON, nullable=True)
    session_id = Column(GUID(), ForeignKey("conversation_sessions.id"), nullable=True)
    run_id = Column(GUID(), ForeignKey("agent_runs.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    agent = relationship("Agent", foreign_keys=[agent_id])
    session = relationship("ConversationSession", foreign_keys=[session_id])
    run = relationship("AgentRun", foreign_keys=[run_id])
