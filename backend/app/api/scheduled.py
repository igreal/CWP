"""Tareas programadas de los agentes (consola)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_page_edit, require_page_view
from app.services import scheduled_tasks as S

router = APIRouter()


def _err(exc: Exception) -> HTTPException:
    msg = str(exc)
    return HTTPException(status_code=404 if "no encontrad" in msg else 400, detail=msg)


@router.get("")
def list_scheduled(db: Session = Depends(get_db), user=Depends(require_page_view("agentes"))):
    return {"tareas": S.list_tasks(db)}


class TaskPatch(BaseModel):
    activa: Optional[bool] = None
    cron: Optional[str] = Field(default=None, max_length=120)
    tarea: Optional[str] = Field(default=None, max_length=2000)


class TaskCreate(BaseModel):
    """cron (programada) · cada_min sin cron (cola continua) · evento + cada_min (evento MCP)."""
    agente: str = Field(min_length=1, max_length=80)
    cron: Optional[str] = Field(default=None, max_length=120)
    tarea: str = Field(min_length=3, max_length=2000)
    cada_min: Optional[int] = Field(default=None, ge=1, le=1440)
    evento: Optional[dict] = None


@router.post("", status_code=201)
def create_scheduled(data: TaskCreate, db: Session = Depends(get_db), user=Depends(require_page_edit("agentes"))):
    try:
        if not data.cron and not data.cada_min and not data.evento:
            raise S.ScheduleError("Indica una programación cron, un intervalo (cola continua) o un evento MCP")
        return S.create_task(db, data.agente, data.cron, data.tarea, cada_min=data.cada_min, evento=data.evento)
    except S.ScheduleError as exc:
        raise _err(exc) from exc


@router.patch("/{agente}/{trigger_id}")
def patch_scheduled(agente: str, trigger_id: str, data: TaskPatch, db: Session = Depends(get_db),
                    user=Depends(require_page_edit("agentes"))):
    try:
        return S.update_task(db, agente, trigger_id, activa=data.activa, cron=data.cron, tarea=data.tarea)
    except S.ScheduleError as exc:
        raise _err(exc) from exc


@router.delete("/{agente}/{trigger_id}")
def delete_scheduled(agente: str, trigger_id: str, db: Session = Depends(get_db),
                     user=Depends(require_page_edit("agentes"))):
    try:
        S.delete_task(db, agente, trigger_id)
    except S.ScheduleError as exc:
        raise _err(exc) from exc
    return {"ok": True}


@router.post("/{agente}/{trigger_id}/ejecutar", status_code=202)
def run_scheduled(agente: str, trigger_id: str, db: Session = Depends(get_db),
                  user=Depends(require_page_edit("agentes"))):
    try:
        S.run_now(db, agente, trigger_id)
    except S.ScheduleError as exc:
        raise _err(exc) from exc
    return {"ok": True, "mensaje": "Tarea lanzada: el resultado llegará al inbox del responsable del agente."}
