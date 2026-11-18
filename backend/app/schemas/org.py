"""Payloads de organigrama híbrido y mapa de procesos."""
from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

UnitKind = Literal["direccion", "area", "equipo"]
Dara = Literal["delegar", "automatizar", "redisenar", "abandonar", "mantener"]
StepKind = Literal["inicio", "tarea", "accion", "decision", "espera", "aprobacion", "fin"]
LaneKind = Literal["humano", "agente", "sistema", "externo"]
ProcessStatus = Literal["borrador", "activo", "en_rediseno"]
AgentRelation = Literal["responsable", "usa"]

_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")


def _key(value: str) -> str:
    value = (value or "").strip().lower()
    if not _KEY_RE.match(value):
        raise ValueError("Clave no válida: minúsculas, números, _ o -, hasta 40 caracteres")
    return value


class Responsibility(BaseModel):
    id: Optional[str] = None
    text: str = Field(min_length=1, max_length=500)
    dara: Optional[Dara] = None
    current_level: int = Field(default=0, ge=0, le=5)
    target_level: int = Field(default=0, ge=0, le=5)
    agent_id: Optional[str] = None
    dedicacion_pct: Optional[int] = Field(default=None, ge=0, le=100)


class UnitPayload(BaseModel):
    slug: str
    name: str = Field(min_length=1, max_length=200)
    kind: UnitKind = "area"
    parent_id: Optional[str] = None
    description: Optional[str] = None
    sort_order: int = 0

    _slug = field_validator("slug")(lambda cls, v: _key(v))


class UnitPatch(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    kind: Optional[UnitKind] = None
    parent_id: Optional[str] = None
    description: Optional[str] = None
    sort_order: Optional[int] = None


class PositionPayload(BaseModel):
    code: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=1, max_length=200)
    unit_id: Optional[str] = None
    reports_to_id: Optional[str] = None
    mission: Optional[str] = None
    description: Optional[str] = None
    responsibilities: list[Responsibility] = Field(default_factory=list)
    competencies: list[str] = Field(default_factory=list)
    kpis: list[str] = Field(default_factory=list)
    systems: list[str] = Field(default_factory=list)
    sort_order: int = 0

    @field_validator("code")
    @classmethod
    def _code(cls, v: str) -> str:
        return v.strip().upper()


class PositionPatch(BaseModel):
    code: Optional[str] = Field(default=None, min_length=1, max_length=40)
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    unit_id: Optional[str] = None
    reports_to_id: Optional[str] = None
    mission: Optional[str] = None
    description: Optional[str] = None
    responsibilities: Optional[list[Responsibility]] = None
    competencies: Optional[list[str]] = None
    kpis: Optional[list[str]] = None
    systems: Optional[list[str]] = None
    sort_order: Optional[int] = None


class PersonAgentLink(BaseModel):
    agent_id: str
    relation: AgentRelation = "responsable"


class PersonPayload(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    email: Optional[str] = Field(default=None, max_length=255)
    position_id: Optional[str] = None
    user_id: Optional[str] = None
    location: Optional[str] = Field(default=None, max_length=120)
    is_active: bool = True
    agents: list[PersonAgentLink] = Field(default_factory=list)


class PersonPatch(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    email: Optional[str] = Field(default=None, max_length=255)
    position_id: Optional[str] = None
    user_id: Optional[str] = None
    location: Optional[str] = Field(default=None, max_length=120)
    is_active: Optional[bool] = None
    agents: Optional[list[PersonAgentLink]] = None


class Lane(BaseModel):
    key: str
    name: str = Field(min_length=1, max_length=120)
    kind: LaneKind = "humano"
    position_id: Optional[str] = None
    agent_id: Optional[str] = None

    _k = field_validator("key")(lambda cls, v: _key(v))


class StepLink(BaseModel):
    to: str
    label: Optional[str] = Field(default=None, max_length=80)


class Step(BaseModel):
    key: str
    name: str = Field(min_length=1, max_length=200)
    kind: StepKind = "tarea"
    lane_key: Optional[str] = None
    description: Optional[str] = None
    dara: Optional[Dara] = None
    current_level: int = Field(default=0, ge=0, le=5)
    target_level: int = Field(default=0, ge=0, le=5)
    agent_id: Optional[str] = None
    tools: list[str] = Field(default_factory=list)
    # None = conservar las del paso con la misma clave (el editor no las toca)
    skills: Optional[list[str]] = None
    sla: Optional[str] = Field(default=None, max_length=120)
    duration_min: Optional[int] = Field(default=None, ge=0)
    next: list[StepLink] = Field(default_factory=list)

    _k = field_validator("key")(lambda cls, v: _key(v))


class ProcessPayload(BaseModel):
    code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=200)
    unit_id: Optional[str] = None
    owner_position_id: Optional[str] = None
    trigger: Optional[str] = None
    description: Optional[str] = None
    frequency: Optional[str] = Field(default=None, max_length=80)
    volume_month: Optional[int] = Field(default=None, ge=0)
    status: ProcessStatus = "activo"
    lanes: list[Lane] = Field(default_factory=list)
    steps: list[Step] = Field(default_factory=list)
    # Seguimiento en vivo (fuente de instancias). None = conservar el actual; {} = quitarlo.
    tracking: Optional[dict] = None

    @field_validator("code")
    @classmethod
    def _code(cls, v: str) -> str:
        return v.strip().upper()
