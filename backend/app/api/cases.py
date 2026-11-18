"""Expedientes: orquestación entre agentes y personas (consola)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, verify_csrf
from app.models.case import Case, CaseStep
from app.services import case_service as CS

router = APIRouter()


def _case_or_404(db: Session, case_id: str, user) -> Case:
    c = db.get(Case, case_id)
    if c is None or not CS.can_see(db, c, user):
        raise HTTPException(status_code=404, detail="Expediente no encontrado")
    return c


def _step_or_404(db: Session, step_id: str, user) -> CaseStep:
    s = db.get(CaseStep, step_id)
    if s is None:
        raise HTTPException(status_code=404, detail="Paso no encontrado")
    _case_or_404(db, str(s.case_id), user)
    return s


def _err(exc: Exception) -> HTTPException:
    return HTTPException(status_code=400, detail=str(exc))


@router.get("")
def list_cases(scope: str = Query("abiertos", pattern="^(abiertos|cerrados|todos|mios)$"),
               db: Session = Depends(get_db), user=Depends(get_current_user)):
    return {"expedientes": [CS.case_out(db, c) for c in CS.list_cases(db, user, scope)]}


@router.get("/bandeja")
def my_queue(db: Session = Depends(get_db), user=Depends(get_current_user)):
    out = []
    for s in CS.my_queue(db, user):
        c = db.get(Case, s.case_id)
        out.append({**CS.step_out(s), "codigo": c.code, "titulo": c.title,
                    "accion": "revisar" if s.status == "en_revision" else "atender"})
    return {"pendiente": out}


@router.get("/metricas")
def metrics(days: int = Query(90, ge=7, le=365), db: Session = Depends(get_db), user=Depends(get_current_user)):
    return {"dias": days, "agentes": CS.review_metrics(db, days)}


@router.get("/destinos")
def destinations(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return {"destinos": CS.directory(db)}


@router.get("/{case_id}")
def get_case(case_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    return CS.case_out(db, _case_or_404(db, case_id, user), full=True)


class CaseIn(BaseModel):
    titulo: str = Field(min_length=3, max_length=300)
    descripcion: Optional[str] = Field(default=None, max_length=8000)
    destino: str = Field(min_length=1, max_length=120)
    encargo: str = Field(min_length=3, max_length=6000)
    entregable: Optional[str] = Field(default=None, max_length=2000)
    prioridad: str = "normal"


@router.post("", status_code=201)
def create_case(data: CaseIn, db: Session = Depends(get_db), user=Depends(verify_csrf)):
    try:
        c = CS.create_case(db, title=data.titulo, description=data.descripcion, destination=data.destino,
                           request=data.encargo, expected=data.entregable, owner_user=user,
                           created_by_user=user, priority=data.prioridad)
    except CS.CaseError as exc:
        db.rollback()
        raise _err(exc) from exc
    db.commit()
    CS.kick(db)
    return CS.case_out(db, c, full=True)


class StepIn(BaseModel):
    destino: str = Field(min_length=1, max_length=120)
    encargo: str = Field(min_length=3, max_length=6000)
    entregable: Optional[str] = Field(default=None, max_length=2000)
    padre: Optional[str] = None


@router.post("/{case_id}/pasos", status_code=201)
def add_step(case_id: str, data: StepIn, db: Session = Depends(get_db), user=Depends(verify_csrf)):
    c = _case_or_404(db, case_id, user)
    parent = _step_or_404(db, data.padre, user) if data.padre else None
    try:
        CS.add_step(db, c, parent, data.destino, data.encargo, data.entregable, requested_by_user=user)
    except CS.CaseError as exc:
        db.rollback()
        raise _err(exc) from exc
    db.commit()
    CS.kick(db)
    return CS.case_out(db, c, full=True)


class CompleteIn(BaseModel):
    resultado: str = Field(min_length=1, max_length=20000)
    completado: bool = True


@router.post("/pasos/{step_id}/completar")
def complete_step(step_id: str, data: CompleteIn, db: Session = Depends(get_db), user=Depends(verify_csrf)):
    s = _step_or_404(db, step_id, user)
    if s.assignee_agent_id:
        raise HTTPException(status_code=400, detail="Los pasos de agente se revisan, no se completan a mano")
    try:
        CS.complete_step(db, s, data.resultado, ok=data.completado, user=user)
    except CS.CaseError as exc:
        db.rollback()
        raise _err(exc) from exc
    db.commit()
    CS.kick(db)
    return CS.case_out(db, db.get(Case, s.case_id), full=True)


class ReviewIn(BaseModel):
    decision: str = Field(pattern="^(aprobado|corregido|devuelto|rechazado)$")
    nota: Optional[str] = Field(default=None, max_length=4000)
    resultado: Optional[str] = Field(default=None, max_length=20000)


@router.post("/pasos/{step_id}/revisar")
def review_step(step_id: str, data: ReviewIn, db: Session = Depends(get_db), user=Depends(verify_csrf)):
    s = _step_or_404(db, step_id, user)
    c = db.get(Case, s.case_id)
    if str(s.reviewer_user_id) != str(user.id) and str(c.owner_user_id) != str(user.id) and not CS.is_case_admin(db, user):
        raise HTTPException(status_code=403, detail="Solo la persona responsable puede revisar este resultado")
    try:
        CS.review_step(db, s, user, data.decision, data.nota, data.resultado)
    except CS.CaseError as exc:
        db.rollback()
        raise _err(exc) from exc
    db.commit()
    CS.kick(db)
    return CS.case_out(db, c, full=True)


class CommentIn(BaseModel):
    texto: str = Field(min_length=1, max_length=4000)


@router.post("/{case_id}/comentarios")
def add_comment(case_id: str, data: CommentIn, db: Session = Depends(get_db), user=Depends(verify_csrf)):
    c = _case_or_404(db, case_id, user)
    try:
        CS.comment(db, c, user, data.texto)
    except CS.CaseError as exc:
        raise _err(exc) from exc
    db.commit()
    return CS.case_out(db, c, full=True)


class CloseIn(BaseModel):
    resultado: Optional[str] = Field(default=None, max_length=20000)
    cancelar: bool = False


@router.post("/{case_id}/cerrar")
def close_case(case_id: str, data: CloseIn, db: Session = Depends(get_db), user=Depends(verify_csrf)):
    c = _case_or_404(db, case_id, user)
    if str(c.owner_user_id) != str(user.id) and not CS.is_case_admin(db, user):
        raise HTTPException(status_code=403, detail="Solo el responsable del expediente puede cerrarlo")
    try:
        CS.close_case(db, c, user, result=data.resultado, cancel=data.cancelar)
    except CS.CaseError as exc:
        raise _err(exc) from exc
    db.commit()
    return CS.case_out(db, c, full=True)
