from sqlalchemy import UniqueConstraint
from sqlalchemy import Column, DateTime, String, Text
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime

from app.core.database import Base
from app.core.tenancy import TenantScoped, DepartmentShared
from app.core.db_types import GUID, PortableJSON
from app.models.agent import agent_knowledge, skill_knowledge


class KnowledgeDoc(DepartmentShared, TenantScoped, Base):
    __tablename__ = "knowledge_docs"
    __table_args__ = (UniqueConstraint("tenant_id", "department_id", "slug", name="uq_knowledge_docs_dept_slug"),)

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    slug = Column(String(80), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    type = Column(String(32), nullable=False, default="criterio")
    version = Column(String(16), nullable=False, default="v1")
    status = Column(String(32), nullable=False, default="publicado")
    updated_label = Column(String(32), nullable=True)
    updated_by = Column(String(200), nullable=True)
    summary = Column(Text, nullable=True)
    when_use = Column(PortableJSON, nullable=False, default=list)
    not_for = Column(PortableJSON, nullable=False, default=list)
    excerpt = Column(Text, nullable=True)
    editable = Column(String(32), nullable=True)
    history = Column(PortableJSON, nullable=False, default=list)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    agents = relationship("Agent", secondary=agent_knowledge, back_populates="knowledge_docs")
    skills = relationship("Skill", secondary=skill_knowledge, back_populates="knowledge_docs")
