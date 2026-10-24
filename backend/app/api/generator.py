"""CWP 6.0 · Generador de agentes desde una descripción de proceso + Mini-yo."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, verify_csrf
from app.models.user import User
from app.services import agent_generator as GEN
from app.services import miniyo as MINIYO

router = APIRouter()


class FicheroIn(BaseModel):
    nombre: str = "fichero"
    contenido: str = ""


class PlanIn(BaseModel):
    descripcion: str = Field(min_length=1)
    ficheros: list[FicheroIn] = []


class AplicarIn(BaseModel):
    plan: dict[str, Any]


@router.get("/generador/contexto")
def generador_contexto(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Catálogo actual que el LLM tiene en cuenta (para mostrarlo en la UI)."""
    return GEN.catalogo(db)


@router.post("/generador/plan")
def generador_plan(
    body: PlanIn,
    db: Session = Depends(get_db),
    user: User = Depends(verify_csrf),
):
    """Genera el plan (agentes, skills, tools, conocimiento) sin aplicar nada."""
    try:
        return GEN.generate_plan(db, body.descripcion, [f.model_dump() for f in body.ficheros])
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:  # noqa: BLE001 — fallo del LLM o del parseo
        raise HTTPException(status_code=502, detail=f"No se pudo generar el plan: {exc}")


@router.post("/generador/aplicar")
def generador_aplicar(
    body: AplicarIn,
    db: Session = Depends(get_db),
    user: User = Depends(verify_csrf),
):
    """Aplica el plan aprobado: crea skills, agentes y grants."""
    try:
        return GEN.apply_plan(db, user, body.plan)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/miniyo")
def get_miniyo(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Devuelve (creándolo si hace falta) el agente generalista del usuario."""
    try:
        agente = MINIYO.ensure_miniyo(db, user)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {
        "slug": agente.slug,
        "nombre": agente.name,
        "icono": agente.icon,
        "mision": agente.mission,
    }
