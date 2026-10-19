from sqlalchemy import UniqueConstraint
"""Áreas de capacidades: tipologías y subgrupos anidados (árbol SQL).

Un área es un nodo del catálogo de skills (ej. `vays/`, `vays/fase-1/`).
Las skills viven en un nodo; no hay ACL por área (se asignan al agente una a una).
"""
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Unicode, UnicodeText
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime

from app.core.database import Base
from app.core.tenancy import TenantScoped, DepartmentScoped
from app.core.db_types import GUID


class SkillArea(DepartmentScoped, TenantScoped, Base):
    __tablename__ = "skill_areas"
    __table_args__ = (UniqueConstraint("tenant_id", "department_id", "path", name="uq_skill_areas_dept_path"),)

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    slug = Column(String(80), nullable=False)
    name = Column(Unicode(200), nullable=False)
    # Ruta única con barra final: vays/ · vays/fase-1/
    path = Column(String(400), nullable=False, index=True)
    description = Column(UnicodeText, nullable=True)
    parent_id = Column(GUID(), ForeignKey("skill_areas.id"), nullable=True)
    sort_order = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    parent = relationship("SkillArea", remote_side="SkillArea.id", back_populates="children")
    children = relationship("SkillArea", back_populates="parent")
    skills = relationship("Skill", back_populates="area")
