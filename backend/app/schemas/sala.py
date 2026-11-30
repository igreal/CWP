"""CWP10 · Esquemas de la sala de discusión."""
from __future__ import annotations

from pydantic import BaseModel, Field


class CreateSalaIn(BaseModel):
    titulo: str | None = None
    # slug del agente moderador; con kit «enjambre» se usa el del preset si falta
    moderador: str | None = None
    miembros: list[str] = Field(default_factory=list)  # slugs del enjambre (sin el moderador)
    modo: str = "propuestas"  # propuestas | libre
    kit: str | None = None  # «enjambre»: siembra el preset negocio+tecnología y lo usa de roster


class SalaMensajeIn(BaseModel):
    texto: str
    para: str | None = None  # slug de un miembro → @mención (solo se despierta a él)


class SalaMiembroIn(BaseModel):
    activo: bool
