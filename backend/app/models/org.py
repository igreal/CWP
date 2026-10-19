"""Organización híbrida y mapa de procesos (CWM · organigrama híbrido, DARA, autonomía).

- Unidades (dirección, áreas, equipos) en árbol.
- Puestos con job description y responsabilidades; cada responsabilidad lleva su
  decisión DARA, nivel de autonomía actual y objetivo, y el digital worker que la asume.
- Personas que ocupan los puestos y digital workers (agentes CWP) de los que son
  responsables o que usan.
- Procesos con carriles (personas, equipos, agentes, sistemas, externos) y pasos
  (tareas, acciones, decisiones, esperas, aprobaciones) con el mismo modelo de gap.
"""
from __future__ import annotations

from sqlalchemy import UniqueConstraint

import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Unicode, UnicodeText
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.core.tenancy import TenantScoped, DepartmentScoped
from app.core.db_types import GUID, PortableJSON


def _uuid() -> str:
    return str(uuid.uuid4())


class OrgUnit(DepartmentScoped, TenantScoped, Base):
    __tablename__ = "org_units"
    __table_args__ = (UniqueConstraint("tenant_id", "department_id", "slug", name="uq_org_units_dept_slug"),)

    id = Column(GUID(), primary_key=True, default=_uuid)
    slug = Column(String(80), nullable=False, index=True)
    name = Column(Unicode(200), nullable=False)
    # direccion · area · equipo
    kind = Column(String(32), nullable=False, default="area")
    parent_id = Column(GUID(), ForeignKey("org_units.id", ondelete="SET NULL"), nullable=True, index=True)
    description = Column(UnicodeText, nullable=True)
    sort_order = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    positions = relationship("OrgPosition", back_populates="unit")


class OrgPosition(DepartmentScoped, TenantScoped, Base):
    """Puesto de trabajo (no la persona): misión, job description y responsabilidades."""

    __tablename__ = "org_positions"
    __table_args__ = (UniqueConstraint("tenant_id", "department_id", "code", name="uq_org_positions_dept_code"),)

    id = Column(GUID(), primary_key=True, default=_uuid)
    code = Column(String(40), nullable=False, index=True)
    title = Column(Unicode(200), nullable=False)
    unit_id = Column(GUID(), ForeignKey("org_units.id", ondelete="SET NULL"), nullable=True, index=True)
    reports_to_id = Column(GUID(), ForeignKey("org_positions.id", ondelete="SET NULL"), nullable=True, index=True)
    mission = Column(UnicodeText, nullable=True)
    description = Column(UnicodeText, nullable=True)
    # [{id, text, dara, current_level, target_level, agent_id, dedicacion_pct}]
    responsibilities = Column(PortableJSON, nullable=False, default=list)
    competencies = Column(PortableJSON, nullable=False, default=list)
    kpis = Column(PortableJSON, nullable=False, default=list)
    systems = Column(PortableJSON, nullable=False, default=list)
    sort_order = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    unit = relationship("OrgUnit", back_populates="positions")
    people = relationship("OrgPerson", back_populates="position")


class OrgPerson(DepartmentScoped, TenantScoped, Base):
    __tablename__ = "org_people"

    id = Column(GUID(), primary_key=True, default=_uuid)
    full_name = Column(Unicode(200), nullable=False)
    email = Column(String(255), nullable=True)
    position_id = Column(GUID(), ForeignKey("org_positions.id", ondelete="SET NULL"), nullable=True, index=True)
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    location = Column(Unicode(120), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    sort_order = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    position = relationship("OrgPosition", back_populates="people")
    agent_links = relationship("OrgPersonAgent", back_populates="person", cascade="all, delete-orphan")


class OrgPersonAgent(TenantScoped, Base):
    """Digital worker asociado a una persona: responsable (CWM regla 1) o usuario."""

    __tablename__ = "org_person_agents"

    person_id = Column(GUID(), ForeignKey("org_people.id", ondelete="CASCADE"), primary_key=True)
    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="CASCADE"), primary_key=True)
    # responsable · usa
    relation = Column(String(32), nullable=False, default="responsable")

    person = relationship("OrgPerson", back_populates="agent_links")
    agent = relationship("Agent")


class OrgProcess(DepartmentScoped, TenantScoped, Base):
    __tablename__ = "org_processes"
    __table_args__ = (UniqueConstraint("tenant_id", "department_id", "code", name="uq_org_processes_dept_code"),)

    id = Column(GUID(), primary_key=True, default=_uuid)
    code = Column(String(40), nullable=False, index=True)
    name = Column(Unicode(200), nullable=False)
    unit_id = Column(GUID(), ForeignKey("org_units.id", ondelete="SET NULL"), nullable=True, index=True)
    owner_position_id = Column(GUID(), ForeignKey("org_positions.id", ondelete="SET NULL"), nullable=True)
    trigger = Column(UnicodeText, nullable=True)
    description = Column(UnicodeText, nullable=True)
    frequency = Column(Unicode(80), nullable=True)
    volume_month = Column(Integer, nullable=True)
    # borrador · activo · en_rediseno
    status = Column(String(32), nullable=False, default="activo")
    # [{key, name, kind: humano|agente|sistema|externo, position_id?, agent_id?}]
    lanes = Column(PortableJSON, nullable=False, default=list)
    # Seguimiento en vivo: fuente de las instancias (tool MCP) y correspondencia estado → paso.
    # {fuente: {mcp, tool, args, registros}, id, titulo, estado, responsable, actualizado, fecha,
    #  estados: {estado: [paso, …]}, terminales: {estado: hecho|descartado}, retrabajo: [estado], bloqueo_horas, ref_regex}
    tracking = Column(PortableJSON, nullable=True)
    # CWP Spider: proceso reconstruido por una campaña de descubrimiento (status «descubierto»)
    discovered_campaign_id = Column(GUID(), nullable=True)
    sort_order = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    steps = relationship(
        "OrgProcessStep",
        back_populates="process",
        cascade="all, delete-orphan",
        order_by="OrgProcessStep.position",
    )


class OrgProcessStep(TenantScoped, Base):
    __tablename__ = "org_process_steps"

    id = Column(GUID(), primary_key=True, default=_uuid)
    process_id = Column(GUID(), ForeignKey("org_processes.id", ondelete="CASCADE"), nullable=False, index=True)
    position = Column(Integer, nullable=False, default=0)
    key = Column(String(40), nullable=False)
    name = Column(Unicode(200), nullable=False)
    # inicio · tarea · accion · decision · espera · aprobacion · fin
    kind = Column(String(32), nullable=False, default="tarea")
    lane_key = Column(String(40), nullable=True)
    description = Column(UnicodeText, nullable=True)
    dara = Column(String(32), nullable=True)
    current_level = Column(Integer, nullable=False, default=0)
    target_level = Column(Integer, nullable=False, default=0)
    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="SET NULL"), nullable=True)
    tools = Column(PortableJSON, nullable=False, default=list)
    # Skills (slugs) que el agente del paso aplica en él
    skills = Column(PortableJSON, nullable=True)
    sla = Column(Unicode(120), nullable=True)
    duration_min = Column(Integer, nullable=True)
    # [{to: key, label?}] · vacío = siguiente paso en orden
    next = Column(PortableJSON, nullable=False, default=list)
    # CWP Spider: lo medido en el proceso real
    # {freq_mes, duracion_p50_h, espera_p50_h, fuera_de_sistema_pct, omitido_pct, retrabajo_pct, medido_en, campana}
    medido = Column(PortableJSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    process = relationship("OrgProcess", back_populates="steps")
