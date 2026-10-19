from sqlalchemy import UniqueConstraint
from sqlalchemy import Column, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime

from app.core.database import Base
from app.core.tenancy import TenantScoped, DepartmentScoped
from app.core.db_types import GUID, PortableJSON
from app.models.agent import agent_skills, skill_knowledge


class Skill(DepartmentScoped, TenantScoped, Base):
    __tablename__ = "skills"
    __table_args__ = (UniqueConstraint("tenant_id", "department_id", "slug", name="uq_skills_dept_slug"),)

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    slug = Column(String(80), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    version = Column(String(16), nullable=False, default="v1")
    status = Column(String(32), nullable=False, default="prototipo")
    owner = Column(String(200), nullable=True)
    owner_user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    summary = Column(Text, nullable=True)
    description = Column(Text, nullable=True)
    flujo = Column(PortableJSON, nullable=False, default=list)
    reglas = Column(PortableJSON, nullable=False, default=list)
    done_when = Column(PortableJSON, nullable=False, default=dict)
    required_tools = Column(PortableJSON, nullable=False, default=list)
    guardrails = Column(PortableJSON, nullable=False, default=list)
    history = Column(PortableJSON, nullable=False, default=list)
    area_id = Column(GUID(), ForeignKey("skill_areas.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    agents = relationship("Agent", secondary=agent_skills, back_populates="skills")
    knowledge_docs = relationship("KnowledgeDoc", secondary=skill_knowledge, back_populates="skills")
    area = relationship("SkillArea", back_populates="skills")
