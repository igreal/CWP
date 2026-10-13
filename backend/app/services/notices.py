"""CWP 3.2 · Bandeja de avisos: lo que los agentes (o el sistema en su nombre) le dicen a una persona.

Tipos: aviso · problema · duda · fallo · terminado · accion · respuesta.

Orígenes:
- El agente llama a ``notificar_usuario`` (chat, ciclo, expediente o mensaje del bus).
- El sistema traduce hechos a avisos: un ciclo pide datos o aprobación, propone cerrar, termina,
  falla o escala; un encargo de expediente queda en revisión o escala; un mensaje del bus necesita
  aprobación, falla o dispara un guardarraíl; una tarea programada falla.

Visibilidad: el aviso es de ``user_id`` o de las claves de ``routing`` (como en inbox_items).
Responder a una duda la devuelve al agente como mensaje del bus (mismo hilo).
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Iterable, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.logger import get_logger
from app.models.agent import Agent
from app.models.agent_bus import NOTICE_KINDS, NOTICE_SEVERITY, AgentNotice
from app.models.user import User

logger = get_logger(__name__)

KIND_ICON = {
    "aviso": "🔔",
    "problema": "⚠️",
    "duda": "❓",
    "fallo": "⛔",
    "terminado": "✅",
    "accion": "✋",
    "respuesta": "💬",
}


class NoticeError(Exception):
    pass


def _clean_kind(kind: str) -> str:
    k = (kind or "aviso").strip().lower()
    aliases = {"error": "fallo", "pregunta": "duda", "fin": "terminado", "hecho": "terminado",
               "alerta": "problema", "aprobacion": "accion", "aprobación": "accion"}
    k = aliases.get(k, k)
    return k if k in NOTICE_KINDS else "aviso"


def notify(
    db: Session,
    *,
    kind: str,
    title: str,
    body: str | None = None,
    agent: Agent | None = None,
    user_ids: Iterable[str | None] = (),
    routing: Iterable[str] = (),
    link: dict[str, Any] | None = None,
    requires_reply: bool = False,
    source: str = "agente",
    correlation_id: str | None = None,
    dedupe_key: str | None = None,
) -> list[AgentNotice]:
    """Crea un aviso por persona destinataria (o uno por routing si no hay personas)."""
    kind = _clean_kind(kind)
    uids = []
    for u in user_ids:
        if u and str(u) not in uids:
            uids.append(str(u))
    keys = sorted({str(k).strip().lower() for k in routing if str(k or "").strip()})
    if not uids and not keys:
        keys = ["admin"]
    targets: list[tuple[Optional[str], list[str]]] = [(u, []) for u in uids] or [(None, keys)]
    out: list[AgentNotice] = []
    for uid, rk in targets:
        existing = None
        if dedupe_key:
            q = db.query(AgentNotice).filter(AgentNotice.dedupe_key == dedupe_key, AgentNotice.resolved_at.is_(None))
            q = q.filter(AgentNotice.user_id == uid) if uid else q.filter(AgentNotice.user_id.is_(None))
            existing = q.first()
        if existing is not None:
            existing.kind = kind
            existing.severity = NOTICE_SEVERITY.get(kind, "info")
            existing.title = title[:300]
            existing.body = body
            existing.read_at = None
            existing.archived_at = None
            existing.created_at = datetime.utcnow()
            out.append(existing)
            continue
        n = AgentNotice(
            agent_id=agent.id if agent is not None else None,
            user_id=uid,
            routing=rk,
            kind=kind,
            severity=NOTICE_SEVERITY.get(kind, "info"),
            source=source,
            title=(title or "Aviso")[:300],
            body=(body or None),
            link=link,
            requires_reply=bool(requires_reply),
            correlation_id=correlation_id,
            dedupe_key=dedupe_key,
        )
        db.add(n)
        out.append(n)
    db.flush()
    return out


def safe_notify(db: Session, **kwargs: Any) -> None:
    """Para ganchos del sistema: un aviso nunca debe romper el flujo que lo origina."""
    try:
        with db.begin_nested():
            notify(db, **kwargs)
    except Exception as exc:  # noqa: BLE001
        logger.warning("No se pudo crear el aviso", extra_data={"error": str(exc), "titulo": kwargs.get("title")})


def resolve_by_link(db: Session, tipo: str, ref: str, *, kinds: tuple[str, ...] | None = None) -> int:
    """Al resolverse lo que pedía el aviso (p. ej. el ciclo recibió los datos), deja de estar pendiente."""
    try:
        rows = (
            db.query(AgentNotice)
            .filter(AgentNotice.resolved_at.is_(None), AgentNotice.created_at >= datetime.utcnow() - timedelta(days=60))
            .all()
        )
    except Exception:  # noqa: BLE001 — tabla aún no migrada
        return 0
    n = 0
    for r in rows:
        link = r.link or {}
        if link.get("tipo") == tipo and str(link.get("id")) == str(ref) and (kinds is None or r.kind in kinds):
            r.resolved_at = datetime.utcnow()
            n += 1
    return n


# ─────────────────────────── consulta por persona ───────────────────────────


def _routing_key(db: Session, user: User) -> Optional[str]:
    from app.services.inbox_helpers import routing_key_for_user

    return routing_key_for_user(user, db)


def visible_query(db: Session, user: User):
    key = _routing_key(db, user)
    q = db.query(AgentNotice)
    conds = [AgentNotice.user_id == user.id]
    if key and db.bind is not None and db.bind.dialect.name == "postgresql":
        from sqlalchemy import cast, literal
        from sqlalchemy.dialects.postgresql import JSONB

        import json

        conds.append(AgentNotice.routing.op("@>")(cast(literal(json.dumps([key])), JSONB)))
    return q.filter(or_(*conds)), key


def can_see(db: Session, notice: AgentNotice, user: User) -> bool:
    if notice.user_id and str(notice.user_id) == str(user.id):
        return True
    key = _routing_key(db, user)
    return bool(key and key in (notice.routing or []))


FILTERS = ("todo", "sin_leer", "accion", "dudas", "problemas", "terminados", "archivados")


def list_for_user(db: Session, user: User, filtro: str = "todo", limit: int = 100) -> list[AgentNotice]:
    q, _ = visible_query(db, user)
    if filtro == "archivados":
        q = q.filter(AgentNotice.archived_at.isnot(None))
    else:
        q = q.filter(AgentNotice.archived_at.is_(None))
    if filtro == "sin_leer":
        q = q.filter(AgentNotice.read_at.is_(None))
    elif filtro == "accion":
        q = q.filter(AgentNotice.resolved_at.is_(None),
                     or_(AgentNotice.kind == "accion", AgentNotice.requires_reply.is_(True),
                         AgentNotice.kind == "duda"))
    elif filtro == "dudas":
        q = q.filter(AgentNotice.kind == "duda")
    elif filtro == "problemas":
        q = q.filter(AgentNotice.kind.in_(("problema", "fallo")))
    elif filtro == "terminados":
        q = q.filter(AgentNotice.kind.in_(("terminado", "respuesta")))
    return q.order_by(AgentNotice.created_at.desc()).limit(limit).all()


def counts_for_user(db: Session, user: User) -> dict[str, int]:
    q, _ = visible_query(db, user)
    rows = q.filter(AgentNotice.archived_at.is_(None)).with_entities(
        AgentNotice.kind, AgentNotice.read_at, AgentNotice.resolved_at, AgentNotice.requires_reply,
        AgentNotice.created_at,
    ).all()
    since = datetime.utcnow() - timedelta(hours=24)
    return {
        "total": len(rows),
        "sin_leer": sum(1 for r in rows if r.read_at is None),
        "accion": sum(1 for r in rows if r.resolved_at is None and (r.kind in ("accion", "duda") or r.requires_reply)),
        "dudas": sum(1 for r in rows if r.kind == "duda"),
        "problemas": sum(1 for r in rows if r.kind in ("problema", "fallo")),
        "fallos_24h": sum(1 for r in rows if r.kind == "fallo" and r.created_at >= since),
        "terminados": sum(1 for r in rows if r.kind in ("terminado", "respuesta")),
    }


def notice_out(db: Session, n: AgentNotice, agents: dict[str, Agent] | None = None) -> dict[str, Any]:
    agent = None
    if n.agent_id:
        agent = (agents or {}).get(str(n.agent_id)) or db.get(Agent, n.agent_id)
    return {
        "id": str(n.id),
        "tipo": n.kind,
        "severidad": n.severity,
        "icono": KIND_ICON.get(n.kind, "🔔"),
        "origen": n.source,
        "titulo": n.title,
        "cuerpo": n.body,
        "enlace": n.link,
        "requiere_respuesta": bool(n.requires_reply),
        "respuesta": n.reply,
        "respondido": n.replied_at.isoformat() + "Z" if n.replied_at else None,
        "leido": n.read_at is not None,
        "archivado": n.archived_at is not None,
        "resuelto": n.resolved_at is not None,
        "agente": {"slug": agent.slug, "nombre": agent.name, "icono": agent.icon} if agent else None,
        "correlation_id": n.correlation_id,
        "creado": n.created_at.isoformat() + "Z" if n.created_at else None,
    }


def get_for_user(db: Session, notice_id: str, user: User) -> AgentNotice:
    n = db.get(AgentNotice, notice_id)
    if n is None or not can_see(db, n, user):
        raise NoticeError("Aviso no encontrado")
    return n


def mark(db: Session, n: AgentNotice, *, read: bool | None = None, archived: bool | None = None) -> AgentNotice:
    now = datetime.utcnow()
    if read is not None:
        n.read_at = now if read else None
    if archived is not None:
        n.archived_at = now if archived else None
        if archived and n.read_at is None:
            n.read_at = now
    return n


def mark_all_read(db: Session, user: User) -> int:
    q, _ = visible_query(db, user)
    rows = q.filter(AgentNotice.read_at.is_(None), AgentNotice.archived_at.is_(None)).all()
    now = datetime.utcnow()
    for r in rows:
        r.read_at = now
    return len(rows)


def reply(db: Session, n: AgentNotice, user: User, text: str):
    """La respuesta vuelve al agente como mensaje del bus (en el mismo hilo si lo hay)."""
    from app.services import agent_bus as BUS

    text = (text or "").strip()
    if not text:
        raise NoticeError("Escribe la respuesta")
    if n.agent_id is None:
        raise NoticeError("Este aviso no tiene un agente al que responder")
    agent = db.get(Agent, n.agent_id)
    if agent is None:
        raise NoticeError("El agente ya no existe")
    link = n.link or {}
    reply_to = None
    if link.get("tipo") == "mensaje" and link.get("id"):
        from app.models.agent_bus import BusMessage

        reply_to = db.get(BusMessage, link["id"])
    label = " ".join(p for p in (user.first_name, user.last_name) if p) or user.email
    msg = BUS.publish(
        db,
        sender_kind="persona",
        sender_ref=str(user.id),
        sender_label=label,
        recipient=agent.slug,
        kind="respuesta",
        subject=f"Re: {n.title}"[:300],
        body=f"Respuesta de {label} a tu aviso «{n.title}»:\n\n{text}",
        reply_to=reply_to,
        thread_id=None if reply_to is not None else link.get("hilo"),
        data={"aviso": str(n.id)},
    )
    n.reply = text[:8000]
    n.replied_at = datetime.utcnow()
    n.resolved_at = datetime.utcnow()
    n.read_at = n.read_at or datetime.utcnow()
    return msg


# ─────────────────────────── destinatarios ───────────────────────────


def agent_owner_ids(db: Session, *agents: Agent | None) -> list[str]:
    out: list[str] = []
    for a in agents:
        if a is not None and a.owner_user_id:
            u = db.get(User, a.owner_user_id)
            if u is not None and u.is_active and str(u.id) not in out:
                out.append(str(u.id))
    return out
