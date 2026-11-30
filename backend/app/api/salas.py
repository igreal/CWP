"""CWP10 · API de salas de discusión: chat persona↔moderador + enjambre en el bus + documento."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.inbox import _require_inbox_csrf, _require_inbox_user
from app.core.database import get_db
from app.core.logger import get_logger
from app.models.agent import Agent
from app.models.sala import ROOM_CLOSED, ROOM_OPEN, DiscussionRoom
from app.models.user import User
from app.schemas.sala import CreateSalaIn, SalaMensajeIn, SalaMiembroIn
from app.services import agent_bus as BUS
from app.services import sala_presets, sala_service
from app.services.inbox_helpers import agent_accessible_by_user
from app.services.inbox_service import get_session_for_user

router = APIRouter()
logger = get_logger(__name__)


def _room_or_404(db: Session, room_id: str, user: User) -> DiscussionRoom:
    room = sala_service.room_by_id(db, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Sala no encontrada")
    if get_session_for_user(db, str(room.session_id), user) is None:
        raise HTTPException(status_code=404, detail="Sala no encontrada")
    return room


@router.get("/preset")
def sala_preset(
    db: Session = Depends(get_db),
    user: User = Depends(_require_inbox_user),
):
    """Roster del enjambre preset (negocio + tecnología) y qué miembros ya existen."""
    return {"miembros": sala_presets.preset_preview(db), "moderador": sala_presets.MODERADOR_SLUG}


@router.post("")
def create_sala(
    body: CreateSalaIn,
    db: Session = Depends(get_db),
    user: User = Depends(_require_inbox_csrf),
):
    if body.kit == "enjambre":
        roster = sala_presets.ensure_enjambre(db)
        moderador = next(a for a in roster if a.slug == sala_presets.MODERADOR_SLUG)
        miembros = [a for a in roster if a.slug != moderador.slug]
    else:
        if not body.moderador:
            raise HTTPException(status_code=422, detail="Indica el agente moderador o el kit «enjambre»")
        moderador = BUS.agent_by_ref(db, body.moderador)
        if not agent_accessible_by_user(moderador, user, db):
            raise HTTPException(status_code=403, detail="No puedes usar ese agente como moderador")
        miembros = []
        for slug in dict.fromkeys(body.miembros or []):
            if slug == moderador.slug:
                continue
            try:
                miembros.append(BUS.agent_by_ref(db, slug))
            except BUS.BusError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
        if not miembros:
            raise HTTPException(status_code=422, detail="La sala necesita al menos un miembro además del moderador")
    if len(miembros) > 8:
        raise HTTPException(status_code=422, detail="Máximo 8 miembros en el enjambre")
    room, _session = sala_service.create_room(
        db, user, titulo=body.titulo, moderador=moderador, miembros=miembros, modo=body.modo
    )
    return {"sala": sala_service.room_out(room)}


@router.get("")
def list_salas(
    db: Session = Depends(get_db),
    user: User = Depends(_require_inbox_user),
):
    return {"salas": [sala_service.room_out(r) for r in sala_service.list_rooms(db, user)]}


@router.get("/{room_id}")
def get_sala(
    room_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(_require_inbox_user),
):
    return {"sala": sala_service.room_out(_room_or_404(db, room_id, user))}


@router.get("/{room_id}/feed")
def sala_feed(
    room_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(_require_inbox_user),
):
    room = _room_or_404(db, room_id, user)
    return {"mensajes": sala_service.feed(db, room)}


@router.post("/{room_id}/mensajes")
def sala_mensaje(
    room_id: str,
    body: SalaMensajeIn,
    db: Session = Depends(get_db),
    user: User = Depends(_require_inbox_csrf),
):
    """La persona habla al enjambre: al canal entero o a un miembro (@mención)."""
    room = _room_or_404(db, room_id, user)
    try:
        msg = sala_service.post_to_swarm(db, room, user, body.texto, para=body.para)
    except (ValueError, BUS.BusError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"ok": True, "mensaje": {"id": str(msg.id), "code": msg.code, "hilo": msg.thread_id}}


@router.post("/{room_id}/cerrar")
def cerrar_sala(
    room_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(_require_inbox_csrf),
):
    room = _room_or_404(db, room_id, user)
    sala_service.set_room_status(db, room, ROOM_CLOSED, user)
    return {"sala": sala_service.room_out(room)}


@router.post("/{room_id}/reabrir")
def reabrir_sala(
    room_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(_require_inbox_csrf),
):
    room = _room_or_404(db, room_id, user)
    sala_service.set_room_status(db, room, ROOM_OPEN, user)
    return {"sala": sala_service.room_out(room)}


@router.patch("/{room_id}/miembros/{slug}")
def sala_miembro(
    room_id: str,
    slug: str,
    body: SalaMiembroIn,
    db: Session = Depends(get_db),
    user: User = Depends(_require_inbox_csrf),
):
    room = _room_or_404(db, room_id, user)
    try:
        sala_service.set_member_active(db, room, slug, body.activo)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"sala": sala_service.room_out(room)}
