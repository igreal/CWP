from sqlalchemy import Column, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime

from app.core.database import Base
from app.core.tenancy import TenantScoped
from app.core.db_types import GUID


class AgentAccess(TenantScoped, Base):
    """Quién puede usar o editar un agente (rol o usuario)."""

    __tablename__ = "agent_access"
    __table_args__ = (
        UniqueConstraint(
            "agent_id",
            "principal_type",
            "principal_id",
            name="uq_agent_access_principal",
        ),
    )

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    principal_type = Column(String(16), nullable=False)  # user | role
    principal_id = Column(GUID(), nullable=False, index=True)
    level = Column(String(16), nullable=False, default="use")  # use | edit
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    agent = relationship("Agent", back_populates="access_grants")
