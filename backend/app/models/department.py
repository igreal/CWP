"""CWP 5.0 · departamentos de una empresa.

Cada empresa tiene uno o varios departamentos. Los datos de negocio (agentes, skills, chats,
ciclos, procesos…) pertenecen a un departamento y solo los ve ese departamento; el
conocimiento puede ser general de la empresa (department_id NULL) y lo ven todos.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Unicode, UnicodeText, UniqueConstraint

from app.core.database import Base
from app.core.db_types import GUID, PortableJSON
from app.core.tenancy import TenantScoped

DEFAULT_DEPARTMENT_COLOR = "#3D5AFE"


class Department(TenantScoped, Base):
    __tablename__ = "departments"
    __table_args__ = (UniqueConstraint("tenant_id", "slug", name="uq_departments_tenant_slug"),)

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    slug = Column(String(63), nullable=False, index=True)
    name = Column(Unicode(200), nullable=False)
    # Identidad visual: color (#RRGGBB) y rótulo corto para saber dónde estamos
    color = Column(String(9), nullable=False, default=DEFAULT_DEPARTMENT_COLOR)
    label = Column(Unicode(40), nullable=True)
    description = Column(UnicodeText, nullable=True)
    is_default = Column(Boolean, nullable=False, default=False)
    active = Column(Boolean, nullable=False, default=True)
    sort_order = Column(Integer, nullable=False, default=0)
    settings = Column(PortableJSON, nullable=False, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
