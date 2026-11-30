"""CWP10 · Sala de discusión: chat con un enjambre de agentes sobre un documento vivo.

Una sala reusa tres piezas genéricas del motor:
- la conversación (persona ↔ moderador, con ficheros),
- el bus (canal propio ``sala-xxx`` donde el enjambre delibera, supervisado),
- el lienzo (artefacto markdown que persona y agentes coeditan con versiones por autor).

Este servicio solo monta la sala y traduce entre esas piezas; el protocolo de discusión
vive en la misión de los agentes (preset en ``sala_presets`` o agentes propios).
"""
from __future__ import annotations

import html
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.logger import get_logger
from app.models.agent import Agent
from app.models.agent_bus import BusMessage
from app.models.conversation import ConversationMessage, ConversationSession
from app.models.sala import EDIT_MODES, ROOM_CLOSED, ROOM_OPEN, DiscussionRoom
from app.models.user import User

logger = get_logger(__name__)

MAX_FEED = 200

DOC_TEMPLATE = """# {titulo}

> Idea en discusión. El enjambre la analiza por rondas; cada cambio queda firmado por su autor.

## La idea



## Análisis de negocio



## Análisis técnico



## Riesgos y objeciones



## Evidencia y datos



## Veredicto y próximos pasos

"""


# ─────────────────────────── consultas ───────────────────────────


def room_for_session(db: Session, session_id: str | None) -> DiscussionRoom | None:
    if not session_id:
        return None
    return (
        db.query(DiscussionRoom)
        .filter(DiscussionRoom.session_id == session_id)
        .execution_options(cwp_skip_department_filter=True)
        .first()
    )


def room_for_channel(db: Session, channel_slug: str | None) -> DiscussionRoom | None:
    if not channel_slug:
        return None
    # Sin filtro por departamento: el turno de una entrega del bus corre con el
    # departamento del mensaje entrante, que puede no coincidir con el de la sala.
    return (
        db.query(DiscussionRoom)
        .filter(DiscussionRoom.channel_slug == channel_slug)
        .execution_options(cwp_skip_department_filter=True)
        .first()
    )


def room_by_id(db: Session, room_id: str) -> DiscussionRoom | None:
    return db.get(DiscussionRoom, room_id)


def list_rooms(db: Session, user: User) -> list[DiscussionRoom]:
    return (
        db.query(DiscussionRoom)
        .join(ConversationSession, DiscussionRoom.session_id == ConversationSession.id)
        .filter(ConversationSession.user_id == user.id)
        .order_by(DiscussionRoom.updated_at.desc())
        .all()
    )


def _member(room: DiscussionRoom, slug: str) -> dict[str, Any] | None:
    return next((m for m in (room.miembros or []) if m.get("slug") == slug), None)


def room_out(room: DiscussionRoom) -> dict[str, Any]:
    return {
        "id": str(room.id),
        "session_id": str(room.session_id),
        "titulo": room.titulo,
        "status": room.status,
        "modo_edicion": room.modo_edicion,
        "canal": room.channel_slug,
        "doc_artifact_id": str(room.doc_artifact_id) if room.doc_artifact_id else None,
        "moderador": room.moderador_slug,
        "miembros": list(room.miembros or []),
        "created_at": room.created_at.isoformat() if room.created_at else None,
        "updated_at": room.updated_at.isoformat() if room.updated_at else None,
    }


# ─────────────────────────── ciclo de vida ───────────────────────────


def _new_channel_slug(db: Session) -> str:
    from app.services import agent_bus as BUS

    for _ in range(10):
        slug = f"sala-{uuid.uuid4().hex[:8]}"
        if BUS.get_channel(db, slug) is None:
            return slug
    return f"sala-{uuid.uuid4().hex[:12]}"


def create_room(
    db: Session,
    user: User,
    *,
    titulo: str | None,
    moderador: Agent,
    miembros: list[Agent],
    modo: str = "propuestas",
) -> tuple[DiscussionRoom, ConversationSession]:
    """Sesión + canal del enjambre + documento inicial. Sin commit aún (lo hace create_session)."""
    from app.services import agent_bus as BUS
    from app.services.inbox_service import create_session
    from app.services.workspace_service import create_artifact

    modo = modo if modo in EDIT_MODES else "propuestas"
    roster = [{"slug": moderador.slug, "nombre": moderador.name, "icono": moderador.icon, "rol": "moderador", "activo": True}]
    seen = {moderador.slug}
    for a in miembros:
        if a.slug in seen:
            continue
        seen.add(a.slug)
        roster.append({"slug": a.slug, "nombre": a.name, "icono": a.icon, "rol": "miembro", "activo": True})

    nombres = ", ".join(f"{m['nombre']} ({m['rol']})" for m in roster)
    welcome = (
        f"<p><strong>{html.escape(titulo or 'Sala de discusión')}</strong></p>"
        f"<p>Sala abierta con el enjambre: {html.escape(nombres)}.</p>"
        "<p>Describe tu idea aquí y la llevo a la mesa. Ellos deliberan en el panel «Enjambre» "
        "y el documento del lienzo recoge el análisis, que también puedes editar tú.</p>"
    )
    session = create_session(db, user, moderador, welcome_html=welcome)

    slug = _new_channel_slug(db)
    titulo_clean = (titulo or "").strip()[:200] or f"Sala {slug}"
    channel = BUS.create_channel(
        db,
        user,
        name=f"Sala · {titulo_clean}",
        slug=slug,
        description="Canal del enjambre de una sala de discusión.",
        subscribers=[m["slug"] for m in roster],
    )

    doc = create_artifact(
        db,
        session,
        title=titulo_clean,
        kind="markdown",
        content=DOC_TEMPLATE.format(titulo=titulo_clean),
        author="sala",
    )

    room = DiscussionRoom(
        session_id=session.id,
        channel_slug=channel.slug,
        doc_artifact_id=doc.id,
        moderador_slug=moderador.slug,
        miembros=roster,
        modo_edicion=modo,
        status=ROOM_OPEN,
        titulo=titulo_clean,
        created_by_user_id=user.id,
    )
    db.add(room)
    db.commit()
    db.refresh(room)
    return room, session


def sala_data(room: DiscussionRoom) -> dict[str, Any]:
    """Contexto que viaja en ``data.sala`` de cada mensaje del canal de la sala."""
    return {
        "sala_id": str(room.id),
        "session_id": str(room.session_id),
        "canal": room.channel_slug,
        "artefacto": str(room.doc_artifact_id) if room.doc_artifact_id else None,
        "moderador": room.moderador_slug,
        "modo": room.modo_edicion,
        "estado": room.status,
        "miembros": [{"slug": m.get("slug"), "nombre": m.get("nombre"), "rol": m.get("rol")} for m in (room.miembros or [])],
    }


def set_room_status(db: Session, room: DiscussionRoom, status: str, user: User) -> DiscussionRoom:
    from app.services import agent_bus as BUS

    room.status = ROOM_CLOSED if status == ROOM_CLOSED else ROOM_OPEN
    ch = BUS.get_channel(db, room.channel_slug)
    if ch is not None:
        # Sala cerrada = canal en pausa: los mensajes en cola esperan, nada se pierde.
        BUS.update_channel(db, ch, user, paused=(room.status == ROOM_CLOSED))
    db.commit()
    db.refresh(room)
    return room


def set_member_active(db: Session, room: DiscussionRoom, slug: str, activo: bool) -> DiscussionRoom:
    """Saca o devuelve un miembro del canal (no borra su historial)."""
    from app.services import agent_bus as BUS

    if slug == room.moderador_slug:
        raise ValueError("El moderador no puede salir de la sala")
    miembros = [dict(m) for m in (room.miembros or [])]
    target = next((m for m in miembros if m.get("slug") == slug), None)
    if target is None:
        raise ValueError(f"«{slug}» no está en esta sala")
    target["activo"] = bool(activo)
    room.miembros = miembros
    ch = BUS.get_channel(db, room.channel_slug)
    if ch is not None:
        subs = [m["slug"] for m in miembros if m.get("activo", True)]
        BUS.update_channel(db, ch, None, subscribers=subs)  # type: ignore[arg-type]
    db.commit()
    db.refresh(room)
    return room


# ─────────────────────────── tráfico ───────────────────────────


def post_to_swarm(db: Session, room: DiscussionRoom, user: User, texto: str, para: str | None = None) -> BusMessage:
    """La persona habla al enjambre: canal entero o un miembro (@mención)."""
    from app.services import agent_bus as BUS

    if room.status != ROOM_OPEN:
        raise ValueError("La sala está cerrada")
    texto = (texto or "").strip()
    if not texto:
        raise ValueError("El mensaje está vacío")
    label = BUS._user_label(user)
    data: dict[str, Any] = {"sala": sala_data(room)}
    subject = None
    if para:
        target = _member(room, para)
        if target is None or target.get("slug") == room.moderador_slug:
            raise ValueError("La @mención debe ir a un miembro del enjambre")
        data["mencion"] = target["slug"]
        subject = f"@{target['slug']}"
        texto = f"@{target['slug']} {texto}"
    msg = BUS.publish(
        db,
        sender_kind="persona",
        sender_ref=str(user.id),
        sender_label=label,
        body=texto,
        recipient=para if para else None,
        channel=room.channel_slug,
        kind="pregunta",
        subject=subject,
        data=data,
    )
    BUS.kick(db, msg)
    return msg


def feed(db: Session, room: DiscussionRoom, *, limit: int = MAX_FEED) -> list[dict[str, Any]]:
    """Mensajes del canal de la sala, cronológicos, con el estado de cada entrega."""
    rows = (
        db.query(BusMessage)
        .filter(BusMessage.channel == room.channel_slug)
        .order_by(BusMessage.created_at.desc())
        .limit(limit)
        .all()
    )
    out = []
    for m in reversed(rows):
        out.append(
            {
                "id": str(m.id),
                "code": m.code,
                "sender_kind": m.sender_kind,
                "sender_ref": m.sender_ref,
                "sender_label": m.sender_label,
                "kind": m.kind,
                "subject": m.subject,
                "body": m.body,
                "status": m.status,
                "hilo": m.thread_id,
                "created_at": m.created_at.isoformat() if m.created_at else None,
                "deliveries": [
                    {"agente": d.get("agente"), "nombre": d.get("nombre"), "estado": d.get("estado")}
                    for d in (m.deliveries or [])
                ],
            }
        )
    return out


# ─────────────────────────── puentes con el motor ───────────────────────────


def sala_prompt_section(db: Session, session: ConversationSession | None) -> str:
    """Contexto estructural de la sala para el system prompt del moderador (solo hechos;
    el protocolo lo marca su misión)."""
    room = room_for_session(db, str(session.id) if session is not None else None)
    if room is None or room.status != ROOM_OPEN:
        return ""
    miembros = "; ".join(
        f"{m.get('nombre')} ({m.get('slug')}, {m.get('rol')})"
        + ("" if m.get("activo", True) else " — fuera de la sala")
        for m in (room.miembros or [])
        if m.get("slug") != room.moderador_slug
    )
    modo = (
        "los miembros proponen en el canal y tú integras sus aportaciones en el documento"
        if room.modo_edicion == "propuestas"
        else "cada miembro puede editar el documento directamente con artefacto_actualizar"
    )
    return (
        "## Sala de discusión\n"
        f"Esta conversación es una sala: eres la moderadora y hablas con la persona en este chat; "
        f"el enjambre delibera en el canal del bus «{room.channel_slug}» (escríbeles con enviar_mensaje, "
        "canal = ese nombre sin #).\n"
        f"Miembros: {miembros or 'sin otros miembros'}.\n"
        f"Documento compartido: artefacto {room.doc_artifact_id} del lienzo.\n"
        f"Modo de edición: {room.modo_edicion} — {modo}.\n"
        "Las entregas del canal llegan como mensajes del bus: sintetiza cada ronda en el documento "
        "y cuenta al chat lo esencial."
    )


def note_to_chat(db: Session, sala: dict[str, Any], agent: Agent, text: str) -> None:
    """La síntesis del moderador en su turno del bus también aparece en el chat de la sala."""
    session_id = (sala or {}).get("session_id")
    text = (text or "").strip()
    if not session_id or not text:
        return
    session = db.get(ConversationSession, session_id)
    if session is None:
        return
    from app.services.chat_markdown import markdown_to_safe_html

    db.add(
        ConversationMessage(
            session_id=session.id,
            role="agent",
            content_html=markdown_to_safe_html(text[:8000]),
        )
    )
    db.flush()
