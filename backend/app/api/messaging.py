"""CWP 3.2 · Supervisión de la mensajería entre agentes (API /api/mensajeria)."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_page_edit, require_page_view
from app.models.agent_bus import BusChannel
from app.models.user import User
from app.services import agent_bus as BUS

router = APIRouter()
VIEW = require_page_view("mensajeria")
EDIT = require_page_edit("mensajeria")


def _err(exc: Exception) -> HTTPException:
    return HTTPException(status_code=400, detail=str(exc))


def _msg_or_404(db: Session, ref: str):
    m = BUS.find_message(db, ref)
    if m is None:
        raise HTTPException(status_code=404, detail="Mensaje no encontrado")
    return m


def _chan_or_404(db: Session, slug: str) -> BusChannel:
    c = BUS.get_channel(db, slug)
    if c is None:
        raise HTTPException(status_code=404, detail="Canal no encontrado")
    return c


@router.get("/resumen")
def summary(db: Session = Depends(get_db), user: User = Depends(VIEW)):
    return BUS.summary(db)


@router.get("/agentes")
def agents(db: Session = Depends(get_db), user: User = Depends(VIEW)):
    from app.models.agent import Agent
    from app.services.bus_tools import bus_enabled

    rows = db.query(Agent).filter(Agent.status != "archivado").order_by(Agent.name).all()
    chans = db.query(BusChannel).all()
    return {"agentes": [
        {"slug": a.slug, "nombre": a.name, "icono": a.icon, "activo": bool(a.enabled), "mensajeria": bus_enabled(a),
         "canales": [c.slug for c in chans if a.slug in (c.subscribers or [])]}
        for a in rows
    ]}


# ─────────────────────────── canales ───────────────────────────


@router.get("/canales")
def list_channels(db: Session = Depends(get_db), user: User = Depends(VIEW)):
    return {"canales": [BUS.channel_out(db, c) for c in db.query(BusChannel).order_by(BusChannel.slug).all()]}


class ChannelIn(BaseModel):
    nombre: str = Field(min_length=2, max_length=200)
    slug: Optional[str] = Field(default=None, max_length=80)
    descripcion: Optional[str] = Field(default=None, max_length=4000)
    suscriptores: list[str] = Field(default_factory=list)
    requiere_aprobacion: bool = False


@router.post("/canales")
def create_channel(data: ChannelIn, db: Session = Depends(get_db), user: User = Depends(EDIT)):
    try:
        c = BUS.create_channel(db, user, name=data.nombre, slug=data.slug, description=data.descripcion,
                               subscribers=data.suscriptores, requires_approval=data.requiere_aprobacion)
        db.commit()
    except BUS.BusError as exc:
        db.rollback()
        raise _err(exc) from exc
    return BUS.channel_out(db, c)


class ChannelPatch(BaseModel):
    nombre: Optional[str] = Field(default=None, max_length=200)
    descripcion: Optional[str] = Field(default=None, max_length=4000)
    suscriptores: Optional[list[str]] = None
    requiere_aprobacion: Optional[bool] = None
    pausado: Optional[bool] = None


@router.patch("/canales/{slug}")
def update_channel(slug: str, data: ChannelPatch, db: Session = Depends(get_db), user: User = Depends(EDIT)):
    c = _chan_or_404(db, slug)
    changes: dict[str, Any] = {
        "name": data.nombre, "subscribers": data.suscriptores, "requires_approval": data.requiere_aprobacion,
        "paused": data.pausado,
    }
    if data.descripcion is not None:
        changes["description"] = data.descripcion
    try:
        BUS.update_channel(db, c, user, **changes)
        db.commit()
    except BUS.BusError as exc:
        db.rollback()
        raise _err(exc) from exc
    if data.pausado is False:
        BUS.kick(db)
    return BUS.channel_out(db, c)


@router.delete("/canales/{slug}")
def delete_channel(slug: str, db: Session = Depends(get_db), user: User = Depends(EDIT)):
    c = _chan_or_404(db, slug)
    try:
        BUS.delete_channel(db, c)
        db.commit()
    except BUS.BusError as exc:
        db.rollback()
        raise _err(exc) from exc
    return {"ok": True}


# ─────────────────────────── mensajes ───────────────────────────


@router.get("/mensajes")
def list_messages(canal: Optional[str] = None, estado: Optional[str] = None, agente: Optional[str] = None,
                  hilo: Optional[str] = None, q: Optional[str] = None, directos: bool = False,
                  desde: Optional[datetime] = None, limit: int = Query(100, ge=1, le=500),
                  db: Session = Depends(get_db), user: User = Depends(VIEW)):
    rows = BUS.list_messages(db, channel=canal, status=estado, agent=agente, thread=hilo, q=q, direct=directos,
                             since=desde.replace(tzinfo=None) if desde else None, limit=limit)
    return {"mensajes": [BUS.message_out(m) for m in rows]}


@router.get("/mensajes/{ref}")
def get_message(ref: str, db: Session = Depends(get_db), user: User = Depends(VIEW)):
    return BUS.message_out(_msg_or_404(db, ref), full=True)


@router.get("/hilos/{thread_id}")
def get_thread(thread_id: str, db: Session = Depends(get_db), user: User = Depends(VIEW)):
    rows = BUS.list_messages(db, thread=thread_id, limit=500)
    if not rows:
        raise HTTPException(status_code=404, detail="Hilo no encontrado")
    rows.reverse()
    return {"hilo": thread_id, "tokens": BUS.thread_tokens(db, thread_id),
            "mensajes": [BUS.message_out(m, full=True) for m in rows]}


class MessageIn(BaseModel):
    destino: Optional[str] = Field(default=None, max_length=200)
    canal: Optional[str] = Field(default=None, max_length=80)
    mensaje: str = Field(min_length=1, max_length=20000)
    tipo: str = "instruccion"
    asunto: Optional[str] = Field(default=None, max_length=300)
    prioridad: str = "normal"
    en_respuesta_a: Optional[str] = None
    datos: Optional[dict[str, Any]] = None


@router.post("/mensajes")
def send(data: MessageIn, db: Session = Depends(get_db), user: User = Depends(EDIT)):
    """Una persona deja un mensaje en el bus (a un agente o a un canal)."""
    reply_to = BUS.find_message(db, data.en_respuesta_a) if data.en_respuesta_a else None
    try:
        m = BUS.publish(db, sender_kind="persona", sender_ref=str(user.id), sender_label=BUS._user_label(user),
                        recipient=data.destino or None, channel=(data.canal or "").lstrip("#") or None,
                        kind=data.tipo, subject=data.asunto, body=data.mensaje, data=data.datos,
                        reply_to=reply_to, priority=data.prioridad)
    except BUS.BusError as exc:
        db.rollback()
        raise _err(exc) from exc
    BUS.kick(db, m)
    db.refresh(m)
    return BUS.message_out(m, full=True)


class ActionIn(BaseModel):
    nota: Optional[str] = Field(default=None, max_length=1000)


def _act(db: Session, ref: str, fn, *args, kick: bool = False, **kwargs):
    m = _msg_or_404(db, ref)
    try:
        fn(db, m, *args, **kwargs)
    except BUS.BusError as exc:
        db.rollback()
        raise _err(exc) from exc
    if kick:
        BUS.kick(db, m)
    else:
        db.commit()
    db.refresh(m)
    return BUS.message_out(m, full=True)


@router.post("/mensajes/{ref}/aprobar")
def approve(ref: str, data: ActionIn, db: Session = Depends(get_db), user: User = Depends(EDIT)):
    return _act(db, ref, BUS.approve, user, data.nota, kick=True)


@router.post("/mensajes/{ref}/retener")
def hold(ref: str, data: ActionIn, db: Session = Depends(get_db), user: User = Depends(EDIT)):
    return _act(db, ref, BUS.hold, user, data.nota)


@router.post("/mensajes/{ref}/liberar")
def release(ref: str, data: ActionIn, db: Session = Depends(get_db), user: User = Depends(EDIT)):
    return _act(db, ref, BUS.release, user, data.nota, kick=True)


@router.post("/mensajes/{ref}/cancelar")
def cancel(ref: str, data: ActionIn, db: Session = Depends(get_db), user: User = Depends(EDIT)):
    return _act(db, ref, BUS.cancel, user, data.nota)


@router.post("/hilos/{thread_id}/desbloquear")
def unblock_thread(thread_id: str, db: Session = Depends(get_db), user: User = Depends(EDIT)):
    """Reinicia el presupuesto de IA del hilo y libera sus mensajes retenidos."""
    liberados = BUS.unblock_thread(db, thread_id, user)
    db.commit()
    return {"ok": True, "thread_id": thread_id, "mensajes_liberados": liberados}


@router.post("/desbloquear-todo")
def unblock_all(db: Session = Depends(get_db), user: User = Depends(EDIT)):
    """Desbloquea todos los hilos con mensajes retenidos."""
    out = BUS.unblock_all_held(db, user)
    db.commit()
    return {"ok": True, **out}


@router.post("/mensajes/{ref}/reintentar")
def retry(ref: str, db: Session = Depends(get_db), user: User = Depends(EDIT)):
    return _act(db, ref, BUS.retry, user, kick=True)


class EditIn(BaseModel):
    mensaje: Optional[str] = Field(default=None, max_length=20000)
    asunto: Optional[str] = Field(default=None, max_length=300)
    datos: Optional[dict[str, Any]] = None


@router.patch("/mensajes/{ref}")
def edit(ref: str, data: EditIn, db: Session = Depends(get_db), user: User = Depends(EDIT)):
    return _act(db, ref, BUS.edit, user, body=data.mensaje, subject=data.asunto, data=data.datos)


# ─────────────────────────── grafo (constelación del inbox) ───────────────────────────


@router.get("/grafo")
def message_graph(db: Session = Depends(get_db), user: User = Depends(VIEW)):
    """Nodos y aristas para la vista constelación: canales (miembros) y mensajes
    recientes (24 h) con dirección. Los nodos/agentes los aporta el panel del inbox."""
    from datetime import timedelta

    from app.models.agent_bus import BusMessage

    chans = db.query(BusChannel).all()
    since = datetime.utcnow() - timedelta(hours=24)
    msgs = (
        db.query(BusMessage)
        .filter(BusMessage.created_at >= since,
                BusMessage.status.notin_(["cancelado", "caducado"]))
        .order_by(BusMessage.created_at.desc())
        .limit(300)
        .all()
    )
    return {
        "canales": [
            {"slug": c.slug, "nombre": c.name, "miembros": list(c.subscribers or []),
             "pausado": c.paused, "aprobacion": c.requires_approval}
            for c in chans
        ],
        "mensajes": [
            {"codigo": m.code, "de": m.sender_ref, "para": m.recipient,
             "canal": m.channel, "estado": m.status, "tipo": m.kind,
             "asunto": (m.subject or "")[:80], "en": m.created_at.isoformat()}
            for m in msgs
        ],
    }
