"""CWP 3.2 · Mi inbox: panel de agentes y bandeja de avisos (API /api/bandeja)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, verify_csrf
from app.models.agent import Agent
from app.models.user import User
from app.services import notices as N

router = APIRouter()


def _inbox_user(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> User:
    from app.api.inbox import _require_inbox_user

    return _require_inbox_user(user, db)


def _inbox_csrf(user: User = Depends(verify_csrf), db: Session = Depends(get_db)) -> User:
    from app.api.inbox import _require_inbox_user

    return _require_inbox_user(user, db)


@router.get("/panel")
def panel(db: Session = Depends(get_db), user: User = Depends(_inbox_user)):
    from app.services.agent_panel import build_panel

    return build_panel(db, user)


@router.get("")
def list_notices(filtro: str = Query("todo", pattern="^(" + "|".join(N.FILTERS) + ")$"),
                 limit: int = Query(100, ge=1, le=300),
                 db: Session = Depends(get_db), user: User = Depends(_inbox_user)):
    rows = N.list_for_user(db, user, filtro, limit)
    agent_ids = {str(r.agent_id) for r in rows if r.agent_id}
    agents = {str(a.id): a for a in db.query(Agent).filter(Agent.id.in_(agent_ids)).all()} if agent_ids else {}
    return {"avisos": [N.notice_out(db, r, agents) for r in rows], "contadores": N.counts_for_user(db, user)}


@router.get("/contadores")
def counters(db: Session = Depends(get_db), user: User = Depends(_inbox_user)):
    return N.counts_for_user(db, user)


def _get(db: Session, notice_id: str, user: User):
    try:
        return N.get_for_user(db, notice_id, user)
    except N.NoticeError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


class MarkIn(BaseModel):
    leido: Optional[bool] = None
    archivado: Optional[bool] = None


@router.patch("/{notice_id}")
def mark(notice_id: str, data: MarkIn, db: Session = Depends(get_db), user: User = Depends(_inbox_csrf)):
    n = N.mark(db, _get(db, notice_id, user), read=data.leido, archived=data.archivado)
    db.commit()
    return N.notice_out(db, n)


@router.post("/leer-todo")
def mark_all(db: Session = Depends(get_db), user: User = Depends(_inbox_csrf)):
    n = N.mark_all_read(db, user)
    db.commit()
    return {"marcados": n}


class ReplyIn(BaseModel):
    texto: str = Field(min_length=1, max_length=8000)


@router.post("/{notice_id}/responder")
def reply(notice_id: str, data: ReplyIn, db: Session = Depends(get_db), user: User = Depends(_inbox_csrf)):
    from app.services import agent_bus as BUS

    n = _get(db, notice_id, user)
    try:
        msg = N.reply(db, n, user, data.texto)
    except (N.NoticeError, BUS.BusError) as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    BUS.kick(db, msg)
    db.refresh(n)
    return {"aviso": N.notice_out(db, n), "mensaje": BUS.message_out(msg)}
