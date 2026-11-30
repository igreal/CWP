"""CWP 3.2 · Bus de mensajes entre agentes, supervisado por personas.

Modelo
------
import contextlib
- Un **mensaje** es un documento (JSONB en PostgreSQL) que un agente, una persona o el sistema deja
  para un agente concreto (``recipient``) o para un **canal** (``channel``), cuyos suscriptores
  «escuchan». Cada destinatario es una **entrega** dentro del documento.
- El **despachador** toma los mensajes en cola y despierta a cada agente destinatario con un turno
  de conversación (como un encargo de expediente): el agente lee el mensaje y actúa con sus
  herramientas, puede contestar (``enviar_mensaje`` con ``en_respuesta_a``), hablar con otros
  agentes o avisar a una persona (``notificar_usuario``). Cada hilo mantiene su conversación por
  agente, así que el contexto se conserva entre mensajes del mismo hilo.
- **Redis Streams** (``cwp:bus``) solo avisa al despachador de que hay trabajo para entregarlo al
  momento. Si Redis no está, el ticker barre la cola cada pocos segundos: nada se pierde porque la
  fuente de verdad es PostgreSQL.

Supervisión humana
------------------
- Ver todo el tráfico (Supervisión → Mensajería) e inyectar mensajes.
- Canal **pausado**: sus mensajes esperan en cola hasta reanudarlo.
- Canal **con aprobación**: cada mensaje espera a que una persona lo apruebe (aviso «acción»).
- Mensaje: **retener**, **liberar**, **editar** (mientras no se ha entregado), **cancelar**,
  **reintentar**. Todo queda en el historial del mensaje y en auditoría.

Guardarraíles
-------------
Profundidad de hilo, mensajes por hilo, ritmo por agente, presupuesto de tokens por hilo y
prohibición de escribirse a sí mismo. Al saltar uno, el mensaje queda **retenido** y se avisa.
"""
from __future__ import annotations

import contextvars
import json
import re
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from typing import Any, Optional

from sqlalchemy import func, or_, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logger import get_logger
from app.models.agent import Agent
from app.models.agent_bus import (
    MSG_CANCELLED,
    MSG_DELIVERED,
    MSG_DELIVERING,
    MSG_EDITABLE,
    MSG_ERROR,
    MSG_EXPIRED,
    MSG_HELD,
    MSG_KINDS,
    MSG_OPEN,
    MSG_PENDING_APPROVAL,
    MSG_QUEUED,
    BusChannel,
    BusMessage,
)
from app.models.user import User

logger = get_logger(__name__)

# ─────────────────────────── guardarraíles ───────────────────────────
MAX_HOPS = settings.BUS_MAX_HOPS  # respuestas encadenadas dentro de un hilo
MAX_THREAD_MESSAGES = settings.BUS_MAX_THREAD_MESSAGES  # mensajes por hilo
MAX_PER_AGENT_PER_MINUTE = 20    # ritmo de envío de un agente
MAX_ATTEMPTS = 2                 # intentos de entrega por destinatario
MAX_DEVOLUCIONES = settings.BUS_MAX_DEVOLUCIONES  # devoluciones por pieza y revisor antes de retener
THREAD_TOKEN_BUDGET = settings.BUS_THREAD_TOKEN_BUDGET  # tokens de IA por hilo; 0 = sin límite (BUS_THREAD_TOKEN_BUDGET)
STALE_AFTER = timedelta(minutes=15)
DEFAULT_TTL = timedelta(days=7)  # un mensaje sin entregar caduca a la semana

STREAM_KEY = "cwp:bus"
STREAM_GROUP = "cwp-bus"

_executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="cwp-bus")
_inflight: set[str] = set()
_inflight_lock = threading.Lock()

# Mensaje que el agente está atendiendo en este hilo de ejecución (para contestar en el mismo hilo).
current_delivery: contextvars.ContextVar[Optional[dict[str, Any]]] = contextvars.ContextVar(
    "cwp_bus_current_delivery", default=None
)


class BusError(Exception):
    pass


# ─────────────────────────── utilidades ───────────────────────────


def _now() -> datetime:
    return datetime.utcnow()


def _iso(d: datetime | None) -> str | None:
    return d.isoformat() + "Z" if d else None


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s[:80]


def _next_code(db: Session) -> str:
    # El código es único por empresa (uq_bus_messages_tenant_code): el máximo se busca en toda la
    # empresa, no solo en el departamento actual (si no, el primer mensaje de cada departamento
    # volvía a ser MSG-000001 y chocaba).
    from app.core.tenancy import company_scope

    with company_scope():
        last = db.query(func.max(BusMessage.code)).filter(BusMessage.code.like("MSG-%")).scalar()
    n = int(last.split("-", 1)[1]) + 1 if last else 1
    return f"MSG-{n:06d}"


def _new_thread() -> str:
    return f"HIL-{uuid.uuid4().hex[:10].upper()}"


def _log(msg: BusMessage, action: str, who: str, note: str | None = None, **extra: Any) -> None:
    hist = list(msg.history or [])
    entry = {"accion": action, "por": who, "en": _iso(_now())}
    if note:
        entry["nota"] = note[:1000]
    entry.update({k: v for k, v in extra.items() if v is not None})
    hist.append(entry)
    msg.history = hist


def _user_label(user: User | None) -> str:
    if user is None:
        return "CWP"
    return " ".join(p for p in (user.first_name, user.last_name) if p) or user.email


def _audit(db: Session, msg: BusMessage, *, actor_type: str, actor_label: str, action: str,
           detail: str | None = None, result: str = "OK", user_id: str | None = None) -> None:
    from app.models.audit_event import AuditEvent

    db.add(AuditEvent(correlation_id=msg.thread_id, actor_type=actor_type, actor_label=actor_label[:200],
                      action=action[:200], detail=(detail or f"{msg.code}")[:2000], result=result,
                      user_id=user_id))


def agent_by_ref(db: Session, ref: str, *, only_enabled: bool = True) -> Agent:
    """Slug, código (DW-03) o nombre del agente."""
    raw = (ref or "").strip()
    if not raw:
        raise BusError("Indica el agente destinatario")
    low = raw.lower()
    q = db.query(Agent).filter(Agent.status != "archivado")
    if only_enabled:
        q = q.filter(Agent.enabled.is_(True))
    agents = q.all()
    for a in agents:
        code = (a.name or "").split()[0].lower() if a.name else ""
        if low in (a.slug.lower(), (a.name or "").lower(), code):
            return a
    hits = [a for a in agents if low in (a.name or "").lower()]
    if len(hits) == 1:
        return hits[0]
    names = ", ".join(sorted(a.slug for a in agents)[:40])
    if hits:
        raise BusError(f"«{raw}» es ambiguo; usa el slug exacto. Disponibles: {names}")
    raise BusError(f"No hay ningún agente activo «{raw}». Disponibles: {names}")


def get_channel(db: Session, slug: str) -> Optional[BusChannel]:
    s = (slug or "").strip().lower()
    if s.startswith("canal:"):
        s = s[6:]
    if s.startswith("#"):
        s = s[1:]
    return db.query(BusChannel).filter(BusChannel.slug == s).first()


def channels_for_agent(db: Session, agent: Agent) -> list[BusChannel]:
    return [c for c in db.query(BusChannel).order_by(BusChannel.slug).all() if agent.slug in (c.subscribers or [])]


def _thread_rows(db: Session, thread_id: str):
    """(sender_session_id, deliveries) de todo el hilo — sin cargar cuerpos de hasta 20k."""
    return (
        db.query(BusMessage.sender_session_id, BusMessage.deliveries)
        .filter(BusMessage.thread_id == thread_id)
        .order_by(BusMessage.created_at)
        .all()
    )


def thread_sessions(db: Session, thread_id: str) -> list[str]:
    out: list[str] = []
    for sender_session_id, deliveries in _thread_rows(db, thread_id):
        if sender_session_id and str(sender_session_id) not in out:
            out.append(str(sender_session_id))
        for d in deliveries or []:
            if d.get("sesion") and d["sesion"] not in out:
                out.append(d["sesion"])
    return out


def thread_tokens(db: Session, thread_id: str, since: datetime | None = None) -> int:
    from app.models.llm_usage import LlmUsageEvent

    sessions = thread_sessions(db, thread_id)
    if not sessions:
        return 0
    q = db.query(func.coalesce(func.sum(LlmUsageEvent.total_tokens), 0)).filter(
        LlmUsageEvent.conversation_id.in_(sessions)
    )
    if since is not None:
        q = q.filter(LlmUsageEvent.created_at >= since)
    used = q.scalar()
    return int(used or 0)


def _budget_reset_at(db: Session, thread_id: str) -> datetime | None:
    """Marca de «presupuesto reiniciado»: a partir de ella el hilo vuelve a tener margen."""
    from app.models.audit_event import AuditEvent

    return (
        db.query(func.max(AuditEvent.created_at))
        .filter(
            AuditEvent.correlation_id == thread_id,
            AuditEvent.action == "bus · presupuesto reiniciado",
        )
        .scalar()
    )


# ─────────────────────────── publicar ───────────────────────────


def publish(
    db: Session,
    *,
    sender_kind: str,
    sender_label: str,
    body: str,
    sender_ref: str | None = None,
    recipient: str | None = None,
    channel: str | None = None,
    kind: str = "instruccion",
    subject: str | None = None,
    data: dict[str, Any] | None = None,
    reply_to: BusMessage | None = None,
    thread_id: str | None = None,
    priority: str = "normal",
    sender_session_id: str | None = None,
    ttl: timedelta | None = None,
) -> BusMessage:
    """Deja un mensaje en el bus (sin commit). Aplica canal, aprobación y guardarraíles."""
    body = (body or "").strip()
    if not body:
        raise BusError("El mensaje está vacío")
    kind = (kind or "instruccion").strip().lower()
    if kind not in MSG_KINDS:
        kind = "instruccion"
    priority = priority if priority in ("baja", "normal", "alta") else "normal"

    sender_agent = None
    if sender_kind == "agente" and sender_ref:
        sender_agent = db.query(Agent).filter(Agent.slug == sender_ref).first()

    # Contestación: hereda hilo y, si no se indica destino, vuelve a quien escribió.
    if reply_to is not None:
        thread_id = reply_to.thread_id
        if not recipient and not channel:
            if reply_to.sender_kind == "agente" and reply_to.sender_ref:
                recipient = reply_to.sender_ref
                origin = _other_department_slug(db, reply_to.department_id)
                if origin:
                    recipient = f"{recipient}@{origin}"
            elif reply_to.channel:
                channel = reply_to.channel
            else:
                raise BusError("El mensaje original no lo envió un agente; indica el destino")

    # CWP 5.0: «agente@departamento» = mensaje a otro departamento de la empresa.
    target_dept = None
    if recipient and "@" in recipient:
        recipient, target_dept = _resolve_department_recipient(db, recipient)
        if target_dept is not None and channel:
            raise BusError("Los canales son internos del departamento: escribe a un agente de otro departamento")

    chan: Optional[BusChannel] = None
    sala_mod: str | None = None
    if channel:
        chan = get_channel(db, channel)
        if chan is None:
            raise BusError(f"No existe el canal «{channel}»")
        from app.services.sala_service import room_for_channel, sala_data

        # Si el canal pertenece a una sala de discusión, todo mensaje lleva su contexto
        # y la moderadora reparte el debate (los broadcasts de la mesa solo la despiertan a ella).
        room = room_for_channel(db, chan.slug)
        if room is not None:
            sala_mod = room.moderador_slug
            merged = dict(data or {})
            merged["sala"] = sala_data(room)
            data = merged
    target_agent: Optional[Agent] = None
    if recipient:
        if target_dept is not None:
            from app.core.tenancy import department_scope

            with department_scope(str(target_dept.id)):
                target_agent = agent_by_ref(db, recipient)
        else:
            target_agent = agent_by_ref(db, recipient)
        if chan is not None and target_agent.slug not in (chan.subscribers or []):
            raise BusError(f"{target_agent.slug} no escucha el canal «{chan.slug}»")
    if chan is None and target_agent is None:
        raise BusError("Indica un agente destinatario o un canal")
    if sender_agent is not None and target_agent is not None and target_agent.id == sender_agent.id:
        raise BusError("Un agente no puede enviarse mensajes a sí mismo")

    if target_agent is not None:
        recipients = [target_agent]
    else:
        slugs = [s for s in (chan.subscribers or []) if not (sender_agent and s == sender_agent.slug)]
        # Sala de discusión: la moderadora reparte el debate. Un broadcast de un miembro
        # o de la persona solo despierta a la moderadora (evita réplicas en cadena N×N);
        # el broadcast de la moderadora llega a toda la mesa.
        if sala_mod and (sender_agent is None or sender_agent.slug != sala_mod):
            slugs = [s for s in slugs if s == sala_mod]
        recipients = db.query(Agent).filter(Agent.slug.in_(slugs)).all() if slugs else []

    now = _now()
    msg = BusMessage(
        code=_next_code(db),
        channel=chan.slug if chan else None,
        sender_kind=sender_kind,
        sender_ref=sender_ref,
        sender_label=(sender_label or "CWP")[:200],
        recipient=target_agent.slug if target_agent else None,
        kind=kind,
        subject=(subject or None) and subject[:300],
        body=body[:20000],
        data=data or None,
        thread_id=thread_id or _new_thread(),
        reply_to_id=reply_to.id if reply_to is not None else None,
        priority=priority,
        status=MSG_QUEUED,
        deliveries=[
            {"agente": a.slug, "nombre": a.name, "estado": "pendiente", "intentos": 0,
             **({"departamento": target_dept.slug} if target_dept is not None else {})}
            for a in recipients
        ],
        target_department_id=target_dept.id if target_dept is not None else None,
        hops=(reply_to.hops + 1) if reply_to is not None else 0,
        history=[],
        sender_session_id=sender_session_id,
        expires_at=now + (ttl or DEFAULT_TTL),
        created_at=now,
        updated_at=now,
    )
    _log(msg, "publicado", sender_label)

    held = _guardrail(db, msg, sender_agent)
    if held:
        msg.status = MSG_HELD
        msg.held_reason = held
        _log(msg, "retenido", "Guardarraíl", held)
    elif not recipients:
        msg.status = MSG_DELIVERED
        msg.delivered_at = now
        _log(msg, "sin destinatarios", "CWP", "El canal no tiene agentes a la escucha")
    elif target_dept is not None:
        # Entre departamentos siempre hay supervisión humana.
        msg.status = MSG_PENDING_APPROVAL
        _log(msg, "pendiente de aprobación", "CWP",
             f"Mensaje a otro departamento ({target_dept.name}): requiere aprobación humana")
    elif chan is not None and chan.requires_approval:
        msg.status = MSG_PENDING_APPROVAL
        _log(msg, "pendiente de aprobación", "CWP", f"El canal «{chan.slug}» requiere aprobación")
    db.add(msg)
    # El código se calcula con MAX()+1 y es único por empresa: si dos procesos
    # (backend + worker) publican a la vez pueden colisionar en el flush; se reintenta.
    for _ in range(4):
        try:
            with db.begin_nested():
                db.flush()
            break
        except IntegrityError as exc:
            if "uq_bus_messages_tenant_code" not in str(exc):
                raise
            msg.code = _next_code(db)
    else:
        raise BusError("No se pudo reservar un código de mensaje único")

    if target_dept is not None and msg.status == MSG_PENDING_APPROVAL:
        from app.core.tenancy import department_scope

        with department_scope(str(target_dept.id)):
            _notify_supervisors(db, msg, "accion", f"Mensaje de otro departamento · {msg.code}",
                                f"{msg.sender_label} → {target_agent.slug}: {(subject or body)[:300]}",
                                agents=[target_agent])
            db.flush()

    if msg.status == MSG_HELD:
        _notify_supervisors(db, msg, "problema", f"Mensaje retenido · {msg.code}",
                            f"{msg.sender_label} → {_dest_label(msg)}: {held}", agents=[sender_agent, target_agent])
    elif msg.status == MSG_PENDING_APPROVAL:
        _notify_supervisors(db, msg, "accion", f"Aprobar mensaje · {msg.code}",
                            f"{msg.sender_label} → #{msg.channel}: {(subject or body)[:300]}",
                            agents=[sender_agent])
    return msg


def _other_department_slug(db: Session, department_id) -> Optional[str]:
    """Slug del departamento si no es el actual (para contestar entre departamentos)."""
    from app.core.tenancy import current_department_id
    from app.models.department import Department

    if not department_id:
        return None
    cur = current_department_id()
    if cur and str(cur) == str(department_id):
        return None
    if not cur:
        return None
    d = db.get(Department, department_id)
    return d.slug if d is not None else None


def _resolve_department_recipient(db: Session, recipient: str):
    """«agente@departamento» → (agente, Department) o (agente, None) si es el propio."""
    from app.core.tenancy import current_department_id
    from app.services.department_service import get_department

    agent_ref, _, dept_ref = recipient.rpartition("@")
    dept = get_department(db, dept_ref)
    if dept is None or not dept.active:
        raise BusError(f"No existe el departamento «{dept_ref}»")
    cur = current_department_id()
    if cur and str(dept.id) == str(cur):
        return agent_ref, None
    return agent_ref, dept


def message_department(msg: BusMessage) -> Optional[str]:
    """Departamento en el que se entrega el mensaje (destino o, si es interno, el propio)."""
    dep = msg.target_department_id or msg.department_id
    return str(dep) if dep else None


def _dest_label(msg: BusMessage) -> str:
    if msg.recipient and msg.channel:
        return f"{msg.recipient} (#{msg.channel})"
    return msg.recipient or f"#{msg.channel}"


def _guardrail(db: Session, msg: BusMessage, sender_agent: Optional[Agent]) -> Optional[str]:
    if msg.hops > MAX_HOPS:
        return f"El hilo supera {MAX_HOPS} respuestas encadenadas (posible bucle entre agentes)"
    n_thread = db.query(func.count(BusMessage.id)).filter(BusMessage.thread_id == msg.thread_id).scalar() or 0
    if n_thread >= MAX_THREAD_MESSAGES:
        return f"El hilo ya tiene {n_thread} mensajes (máximo {MAX_THREAD_MESSAGES})"
    if sender_agent is not None:
        recent = (
            db.query(func.count(BusMessage.id))
            .filter(BusMessage.sender_ref == sender_agent.slug, BusMessage.created_at >= _now() - timedelta(minutes=1))
            .scalar()
            or 0
        )
        if recent >= MAX_PER_AGENT_PER_MINUTE:
            return f"{sender_agent.slug} ha enviado {recent} mensajes en un minuto"
        devol = _devolution_guard(db, msg, sender_agent)
        if devol:
            return devol
        if n_thread and THREAD_TOKEN_BUDGET > 0:
            used = thread_tokens(db, msg.thread_id, since=_budget_reset_at(db, msg.thread_id))
            if used >= THREAD_TOKEN_BUDGET:
                return f"Presupuesto de IA del hilo agotado ({used:,} tokens)".replace(",", ".")
    return None


_PIECE_RE = re.compile(r"\b([A-Z]{2,6}-\d{4}-\d{3,5})\b")
_DEVOL_RE = re.compile(r"devuelt|devoluci|·\s*devuelto\b", re.I)
_ROUND_GAP = timedelta(minutes=20)


def _is_devolution(subject: str | None, data: Any) -> bool:
    if isinstance(data, dict) and data.get("devolucion") not in (None, "", False):
        return True
    return bool(_DEVOL_RE.search(subject or ""))


def _piece_ref(msg: BusMessage) -> str | None:
    if isinstance(msg.data, dict) and isinstance(msg.data.get("pieza"), str):
        m = _PIECE_RE.search(msg.data["pieza"].upper())
        if m:
            return m.group(1)
    m = _PIECE_RE.search(f"{msg.subject or ''} {msg.body or ''}"[:600].upper())
    return m.group(1) if m else None


def _devolution_guard(db: Session, msg: BusMessage, sender_agent: Agent) -> Optional[str]:
    """Tope de devoluciones por pieza: la tercera la decide una persona.

    Cuenta «rondas» de devolución del mismo remitente sobre la misma pieza en 14 días (mensajes
    separados menos de 20 min son la misma ronda: un revisor devuelve a la vez a varios agentes).
    Los mensajes cancelados por una persona no cuentan.
    """
    if MAX_DEVOLUCIONES <= 0 or not _is_devolution(msg.subject, msg.data):
        return None
    piece = _piece_ref(msg)
    if not piece:
        return None
    prev = (
        db.query(BusMessage.created_at, BusMessage.subject, BusMessage.data, BusMessage.body)
        .filter(BusMessage.sender_ref == sender_agent.slug, BusMessage.status != MSG_CANCELLED,
                BusMessage.created_at >= _now() - timedelta(days=14),
                or_(BusMessage.subject.ilike(f"%{piece}%"), BusMessage.body.ilike(f"%{piece}%")))
        .order_by(BusMessage.created_at)
        .all()
    )
    rounds, last = 0, None
    for created, subject, data, _body in prev:
        if not _is_devolution(subject, data):
            continue
        if last is None or created - last > _ROUND_GAP:
            rounds += 1
        last = created
    if last is not None and _now() - last <= _ROUND_GAP:
        return None  # misma ronda que la anterior (otro destinatario de la misma devolución)
    if rounds >= MAX_DEVOLUCIONES:
        return (f"Tope de devoluciones: {piece} ya se ha devuelto {rounds} veces. "
                "La siguiente decisión es de una persona (supervisor del revisor).")
    return None


def _notify_supervisors(db: Session, msg: BusMessage, kind: str, title: str, body: str,
                        agents: list[Optional[Agent]] | None = None) -> None:
    from app.services import notices as N

    owners = N.agent_owner_ids(db, *(agents or []))
    N.safe_notify(
        db, kind=kind, title=title, body=body, agent=next((a for a in (agents or []) if a is not None), None),
        user_ids=owners, routing=["admin"] if not owners else [], source="sistema",
        link={"tipo": "mensaje", "id": str(msg.id), "hilo": msg.thread_id},
        correlation_id=msg.thread_id, dedupe_key=f"bus:{msg.id}:{kind}",
    )


# ─────────────────────────── supervisión ───────────────────────────


def _require_status(msg: BusMessage, allowed: tuple[str, ...], action: str) -> None:
    if msg.status not in allowed:
        raise BusError(f"No se puede {action} un mensaje en estado «{msg.status}»")


def approve(db: Session, msg: BusMessage, user: User, note: str | None = None) -> BusMessage:
    _require_status(msg, (MSG_PENDING_APPROVAL,), "aprobar")
    msg.status = MSG_QUEUED
    _log(msg, "aprobado", _user_label(user), note)
    _audit(db, msg, actor_type="user", actor_label=_user_label(user), action="bus · mensaje aprobado",
           user_id=str(user.id))
    _resolve_notices(db, msg)
    return msg


def hold(db: Session, msg: BusMessage, user: User, reason: str | None = None) -> BusMessage:
    _require_status(msg, (MSG_QUEUED, MSG_PENDING_APPROVAL), "retener")
    msg.status = MSG_HELD
    msg.held_reason = (reason or "Retenido por una persona")[:400]
    _log(msg, "retenido", _user_label(user), reason)
    _audit(db, msg, actor_type="user", actor_label=_user_label(user), action="bus · mensaje retenido",
           detail=f"{msg.code} · {reason or ''}", user_id=str(user.id))
    return msg


def release(db: Session, msg: BusMessage, user: User, note: str | None = None) -> BusMessage:
    _require_status(msg, (MSG_HELD,), "liberar")
    msg.status = MSG_QUEUED
    msg.held_reason = None
    if msg.expires_at and msg.expires_at < _now():
        msg.expires_at = _now() + DEFAULT_TTL
    _log(msg, "liberado", _user_label(user), note)
    _audit(db, msg, actor_type="user", actor_label=_user_label(user), action="bus · mensaje liberado",
           user_id=str(user.id))
    _resolve_notices(db, msg)
    return msg


def unblock_thread(db: Session, thread_id: str, user: User) -> int:
    """Reinicia el presupuesto de IA del hilo y libera sus mensajes retenidos."""
    from app.core.tenancy import tenant_scope

    held = db.query(BusMessage).filter(
        BusMessage.thread_id == thread_id, BusMessage.status == MSG_HELD
    ).all()
    tenant_id = str(held[0].tenant_id) if held else None
    if tenant_id is None:
        m = db.query(BusMessage).filter(BusMessage.thread_id == thread_id).first()
        tenant_id = str(m.tenant_id) if m else None
    with tenant_scope(tenant_id) if tenant_id else contextlib.nullcontext():
        for msg in held:
            msg.status = MSG_QUEUED
            msg.held_reason = None
            if msg.expires_at and msg.expires_at < _now():
                msg.expires_at = _now() + DEFAULT_TTL
            _log(msg, "liberado", _user_label(user), "desbloqueo de hilo")
            _resolve_notices(db, msg)
        from app.models.audit_event import AuditEvent

        db.add(AuditEvent(
            correlation_id=thread_id, actor_type="user", actor_label=_user_label(user)[:200],
            action="bus · presupuesto reiniciado",
            detail=f"{len(held)} mensajes liberados",
            user_id=str(user.id),
        ))
        # El hook de empresa corre en flush: hay que hacerlo dentro del scope del hilo.
        db.flush()
    return len(held)


def unblock_all_held(db: Session, user: User) -> dict[str, int]:
    """Desbloquea todo: reinicia el presupuesto de cada hilo con retenidos y los libera."""
    thread_ids = [
        t for (t,) in db.query(BusMessage.thread_id).filter(BusMessage.status == MSG_HELD).distinct()
    ]
    released = sum(unblock_thread(db, tid, user) for tid in thread_ids)
    return {"hilos_desbloqueados": len(thread_ids), "mensajes_liberados": released}


def edit(db: Session, msg: BusMessage, user: User, *, body: str | None = None, subject: str | None = None,
         data: dict | None = None) -> BusMessage:
    _require_status(msg, MSG_EDITABLE, "editar")
    before = {"cuerpo": msg.body, "asunto": msg.subject}
    if body is not None:
        if not body.strip():
            raise BusError("El mensaje no puede quedar vacío")
        msg.body = body.strip()[:20000]
    if subject is not None:
        msg.subject = subject.strip()[:300] or None
    if data is not None:
        msg.data = data or None
    _log(msg, "editado", _user_label(user), antes=before)
    _audit(db, msg, actor_type="user", actor_label=_user_label(user), action="bus · mensaje editado",
           user_id=str(user.id))
    return msg


def cancel(db: Session, msg: BusMessage, user: User, reason: str | None = None) -> BusMessage:
    _require_status(msg, (MSG_PENDING_APPROVAL, MSG_HELD, MSG_QUEUED, MSG_ERROR), "cancelar")
    msg.status = MSG_CANCELLED
    _log(msg, "cancelado", _user_label(user), reason)
    _audit(db, msg, actor_type="user", actor_label=_user_label(user), action="bus · mensaje cancelado",
           detail=f"{msg.code} · {reason or ''}", user_id=str(user.id))
    _resolve_notices(db, msg)
    return msg


def retry(db: Session, msg: BusMessage, user: User) -> BusMessage:
    _require_status(msg, (MSG_ERROR, MSG_EXPIRED), "reintentar")
    deliveries = []
    for d in msg.deliveries or []:
        if d.get("estado") != "procesado":
            d = {**d, "estado": "pendiente", "intentos": 0, "error": None}
        deliveries.append(d)
    msg.deliveries = deliveries
    msg.status = MSG_QUEUED
    msg.attempts = 0
    msg.expires_at = _now() + DEFAULT_TTL
    _log(msg, "reintento", _user_label(user))
    _audit(db, msg, actor_type="user", actor_label=_user_label(user), action="bus · reintento",
           user_id=str(user.id))
    return msg


def _resolve_notices(db: Session, msg: BusMessage) -> None:
    from app.services import notices as N

    N.resolve_by_link(db, "mensaje", str(msg.id), kinds=("accion", "problema"))


# ─────────────────────────── canales ───────────────────────────


def _clean_subscribers(db: Session, subs: list[str] | None) -> list[str]:
    out: list[str] = []
    for s in subs or []:
        a = agent_by_ref(db, s, only_enabled=False)
        if a.slug not in out:
            out.append(a.slug)
    return out


def create_channel(db: Session, user: User, *, name: str, slug: str | None = None, description: str | None = None,
                   subscribers: list[str] | None = None, requires_approval: bool = False) -> BusChannel:
    slug = _slugify(slug or name)
    if not slug:
        raise BusError("El canal necesita un nombre")
    if get_channel(db, slug) is not None:
        raise BusError(f"Ya existe el canal «{slug}»")
    ch = BusChannel(slug=slug, name=name.strip()[:200], description=(description or None),
                    subscribers=_clean_subscribers(db, subscribers), requires_approval=bool(requires_approval),
                    paused=False, created_by_user_id=user.id if user is not None else None)
    db.add(ch)
    db.flush()
    return ch


def update_channel(db: Session, ch: BusChannel, user: User, **changes: Any) -> BusChannel:
    if "name" in changes and changes["name"]:
        ch.name = str(changes["name"]).strip()[:200]
    if "description" in changes:
        ch.description = changes["description"] or None
    if "subscribers" in changes and changes["subscribers"] is not None:
        ch.subscribers = _clean_subscribers(db, changes["subscribers"])
    for key in ("requires_approval", "paused"):
        if key in changes and changes[key] is not None:
            setattr(ch, key, bool(changes[key]))
    ch.updated_at = _now()
    return ch


def delete_channel(db: Session, ch: BusChannel) -> None:
    open_n = (
        db.query(func.count(BusMessage.id))
        .filter(BusMessage.channel == ch.slug, BusMessage.status.in_(MSG_OPEN))
        .scalar()
        or 0
    )
    if open_n:
        raise BusError(f"El canal tiene {open_n} mensajes sin entregar; cancélalos o espera a que se entreguen")
    db.delete(ch)


# ─────────────────────────── entrega ───────────────────────────


def _responsible_user(db: Session, agent: Agent, msg: BusMessage) -> Optional[User]:
    """Persona en cuyo nombre trabaja el agente (permisos de usuario del chat)."""
    candidates = [agent.owner_user_id]
    if msg.sender_kind == "persona" and msg.sender_ref:
        candidates.insert(0, msg.sender_ref)
    if msg.sender_kind == "agente" and msg.sender_ref:
        sender = db.query(Agent).filter(Agent.slug == msg.sender_ref).first()
        if sender is not None:
            candidates.append(sender.owner_user_id)
    for uid in candidates:
        if uid:
            u = db.get(User, uid)
            if u is not None and u.is_active:
                return u
    from app.core.dependencies import _is_platform_admin

    for u in db.query(User).filter(User.is_active.is_(True)).order_by(User.created_at).limit(50).all():
        if _is_platform_admin(db, u):
            return u
    return None


def _session_for(db: Session, msg: BusMessage, agent: Agent, user: User):
    """Una conversación por agente y hilo: el agente recuerda lo hablado en el hilo."""
    from app.models.conversation import ConversationMessage, ConversationSession
    from app.services.agent_chat_helpers import build_welcome_html

    for _sender_session_id, deliveries in reversed(_thread_rows(db, msg.thread_id)):
        for d in deliveries or []:
            if d.get("agente") == agent.slug and d.get("sesion"):
                s = db.get(ConversationSession, d["sesion"])
                if s is not None:
                    return s
    from app.services.inbox_helpers import new_correlation_id

    s = ConversationSession(correlation_id=new_correlation_id(), user_id=user.id, agent_id=agent.id, status="new")
    db.add(s)
    db.flush()
    db.add(ConversationMessage(session_id=s.id, role="agent", content_html=build_welcome_html(agent)))
    return s


def delivery_prompt(db: Session, msg: BusMessage, agent: Agent) -> str:
    origen = {"agente": "el agente", "persona": "la persona", "sistema": "el sistema"}.get(msg.sender_kind, "")
    head = f"[Mensaje {msg.code} · de {origen} {msg.sender_label}"
    if msg.channel:
        head += f" · canal #{msg.channel}"
    head += f" · tipo {msg.kind} · prioridad {msg.priority} · hilo {msg.thread_id}]"
    parts = [head]
    if msg.subject:
        parts.append(f"Asunto: {msg.subject}")
    parts.append(msg.body)
    if msg.data:
        parts.append("Datos adjuntos (JSON):\n" + json.dumps(msg.data, ensure_ascii=False, default=str)[:6000])
    if msg.reply_to_id:
        orig = db.get(BusMessage, msg.reply_to_id)
        if orig is not None:
            parts.append(f"Es la respuesta a tu mensaje {orig.code}: «{orig.body[:1500]}»")
    sala = msg.data.get("sala") if isinstance(msg.data, dict) else None
    if sala:
        parts.append(
            "Este mensaje pertenece a una sala de discusión: el lienzo de esta sesión está conectado "
            "al documento compartido de la sala — artefacto_listar/leer/actualizar actúan sobre él; "
            "no crees artefactos nuevos. "
            "La sala la modera la moderadora: los mensajes al canal los recoge ella y reparte el debate. "
            "Interviene solo si aportas a la pregunta abierta o te citan; puedes seguir el canal con "
            "leer_mensajes. Si no tienes nada que añadir, termina sin publicar."
        )
    expects = msg.kind in ("pregunta", "instruccion") and msg.sender_kind == "agente"
    parts.append(
        "Actúa según tu misión, tus reglas y tus herramientas. "
        + (f"Quien escribe espera tu respuesta: contesta con `enviar_mensaje` y en_respuesta_a='{msg.code}'. "
           if expects else "")
        + "Si necesitas a una persona (duda, problema, aprobación), usa `notificar_usuario`. "
        "No contestes por contestar: si no hace falta respuesta, termina con un resumen breve de lo que has hecho."
    )
    return "\n\n".join(parts)


def _agent_replied(db: Session, msg: BusMessage, agent: Agent, since: datetime) -> bool:
    return (
        db.query(BusMessage.id)
        .filter(BusMessage.reply_to_id == msg.id, BusMessage.sender_ref == agent.slug, BusMessage.created_at >= since)
        .first()
        is not None
    )


def _html_to_text(html: str) -> str:
    text = re.sub(r"<br\s*/?>|</p>|</li>|</h\d>", "\n", html or "", flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def deliver_one(db: Session, msg: BusMessage, agent: Agent) -> str:
    """Un turno del agente destinatario (bloqueante). Devuelve el texto final del agente."""
    from app.services.inbox_service import send_message

    if not agent.enabled:
        raise BusError(f"{agent.slug} está pausado")
    user = _responsible_user(db, agent, msg)
    if user is None:
        raise BusError("No hay ninguna persona activa responsable del agente")
    session = _session_for(db, msg, agent, user)
    # Escritura bajo FOR UPDATE + populate_existing: con entregas en paralelo varios
    # procesos actualizan la misma columna deliveries; sin lock y sin releer la fila
    # el último commit pisa a los demás.
    locked = db.query(BusMessage).filter(BusMessage.id == msg.id).populate_existing().with_for_update().one()
    deliveries = [dict(d) for d in locked.deliveries or []]
    for d in deliveries:
        if d.get("agente") == agent.slug:
            d["sesion"] = str(session.id)
    locked.deliveries = deliveries
    db.commit()
    db.refresh(session)
    started = _now()
    sala = msg.data.get("sala") if isinstance(msg.data, dict) else None
    token = current_delivery.set({"mensaje": str(msg.id), "codigo": msg.code, "hilo": msg.thread_id,
                                  "agente": agent.slug, "sala": sala})
    try:
        _, agent_msg, _ = send_message(db, session, user, delivery_prompt(db, msg, agent))
    finally:
        current_delivery.reset(token)
    from app.models.audit_event import AuditEvent

    last = (
        db.query(AuditEvent)
        .filter(AuditEvent.session_id == session.id, AuditEvent.actor_type == "agent")
        .order_by(AuditEvent.created_at.desc())
        .first()
    )
    if last is not None and last.created_at >= started and (last.result or "OK").upper() not in ("OK", "PENDIENTE", "PENDING"):
        raise BusError(last.detail or "El agente no pudo trabajar (modelo de IA no disponible)")
    text = _html_to_text(getattr(agent_msg, "content_html", "") or "")
    db.refresh(msg)
    # Sala de discusión: la síntesis del moderador en su turno del bus también llega al chat.
    if sala and text and agent.slug == sala.get("moderador"):
        try:
            from app.services.sala_service import note_to_chat

            note_to_chat(db, sala, agent, text)
            db.commit()
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            logger.info("No se pudo llevar la síntesis de la sala al chat", extra_data={"error": str(exc)})
    # Pregunta de otro agente sin respuesta explícita: su texto final es la respuesta.
    if (msg.kind == "pregunta" and msg.sender_kind == "agente" and text
            and not _agent_replied(db, msg, agent, started)):
        try:
            publish(db, sender_kind="agente", sender_ref=agent.slug, sender_label=agent.name, body=text,
                    kind="respuesta", reply_to=msg, sender_session_id=str(session.id))
        except BusError as exc:
            logger.info("Respuesta automática no enviada", extra_data={"mensaje": msg.code, "motivo": str(exc)})
    # Mensaje de una persona: la contestación del agente le llega a su bandeja.
    if msg.sender_kind == "persona" and msg.sender_ref and text:
        from app.services import notices as N

        N.safe_notify(db, kind="respuesta", title=f"{agent.name} te responde", body=text[:6000], agent=agent,
                      user_ids=[msg.sender_ref], link={"tipo": "mensaje", "id": str(msg.id), "hilo": msg.thread_id},
                      correlation_id=msg.thread_id, requires_reply=False)
    return text


def _execute(tenant_id: str, msg_id: str) -> None:
    from app.core.database import SessionLocal
    from app.core.tenancy import company_scope, tenant_scope

    try:
        db = SessionLocal()
        try:
            with tenant_scope(tenant_id), company_scope():
                msg = db.get(BusMessage, msg_id)
                dept = message_department(msg) if msg is not None else None
            if msg is not None:
                with tenant_scope(tenant_id, dept):
                    msg = db.get(BusMessage, msg_id)
                    if msg is not None:
                        run_message(db, msg)
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            logger.warning("Fallo entregando mensaje del bus", extra_data={"mensaje": msg_id, "error": str(exc)})
        finally:
            db.close()
    finally:
        with _inflight_lock:
            _inflight.discard(msg_id)


def _mark_delivery(db: Session, msg_id: str, slug: str | None, result: dict[str, Any]) -> None:
    """Marca la entrega de `slug` con `result` bajo FOR UPDATE (seguro con entregas
    en paralelo sobre la misma fila)."""
    locked = db.query(BusMessage).filter(BusMessage.id == msg_id).populate_existing().with_for_update().one()
    deliveries = []
    for x in locked.deliveries or []:
        x = dict(x)
        if x.get("agente") == slug:
            x.update(result)
            x["intentos"] = int(x.get("intentos") or 0) + 1
            x["en"] = _iso(_now())
        deliveries.append(x)
    locked.deliveries = deliveries
    db.commit()


# Pool aparte para el fan-out de entregas de un mismo mensaje: run_message espera
# a estas futuras desde _executor; compartir pool podría agotar los hilos y
# bloquearse a sí mismo.
_delivery_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="cwp-bus-dlv")


def _deliver_isolated(tid: str, dept: str | None, msg_id: str, slug: str | None) -> None:
    """Una entrega en sesión propia (fan-out paralelo de un mismo mensaje)."""
    from app.core.database import SessionLocal
    from app.core.tenancy import tenant_scope

    with tenant_scope(tid, dept):
        db = SessionLocal()
        try:
            msg = db.get(BusMessage, msg_id)
            agent = db.query(Agent).filter(Agent.slug == slug).first() if msg is not None else None
            try:
                if msg is None:
                    raise BusError("El mensaje ya no existe")
                if agent is None:
                    raise BusError(f"El agente {slug} ya no existe")
                text = deliver_one(db, msg, agent)
                result: dict[str, Any] = {"estado": "procesado", "resultado": (text or "")[:4000], "error": None}
            except Exception as exc:  # noqa: BLE001
                db.rollback()
                result = {"estado": "error", "error": str(exc)[:1000]}
            _mark_delivery(db, msg_id, slug, result)
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()


def run_message(db: Session, msg: BusMessage) -> BusMessage:
    """Entrega un mensaje ya reclamado (estado «entregando») a sus destinatarios pendientes."""
    pending = [d for d in (msg.deliveries or []) if d.get("estado") in ("pendiente", "error")]
    if len(pending) > 1:
        # Broadcast: cada destinatario es un turno independiente — se entregan en
        # paralelo, cada uno en su sesión y ocupando su ranura de ejecución.
        from app.core.tenancy import require_tenant_id
        from app.services.runtime_quota import run_in_slot

        tid = require_tenant_id()
        dept = message_department(msg)
        futs = [
            _delivery_pool.submit(
                contextvars.copy_context().run,
                run_in_slot,
                tid,
                _deliver_isolated,
                tid,
                dept,
                str(msg.id),
                d.get("agente"),
            )
            for d in pending
        ]
        for f in futs:
            try:
                f.result()
            except Exception as exc:  # noqa: BLE001 — _deliver_isolated ya anota el fallo
                logger.warning("Entrega paralela falló", extra_data={"mensaje": msg.code, "error": str(exc)})
        db.refresh(msg)
    else:
        for d in pending:
            agent = db.query(Agent).filter(Agent.slug == d.get("agente")).first()
            result: dict[str, Any] = {}
            try:
                if agent is None:
                    raise BusError(f"El agente {d.get('agente')} ya no existe")
                text = deliver_one(db, msg, agent)
                result = {"estado": "procesado", "resultado": (text or "")[:4000], "error": None}
            except Exception as exc:  # noqa: BLE001
                db.rollback()
                result = {"estado": "error", "error": str(exc)[:1000]}
            _mark_delivery(db, str(msg.id), d.get("agente"), result)

    db.refresh(msg)
    if msg.status != MSG_DELIVERING:  # una persona lo canceló mientras tanto
        return msg
    states = [x.get("estado") for x in msg.deliveries or []]
    if all(s == "procesado" for s in states):
        msg.status = MSG_DELIVERED
        msg.delivered_at = _now()
        _log(msg, "entregado", "CWP")
    else:
        exhausted = [x for x in msg.deliveries or [] if x.get("estado") == "error"
                     and int(x.get("intentos") or 0) >= MAX_ATTEMPTS]
        if exhausted:
            msg.status = MSG_ERROR
            _log(msg, "error", "CWP", "; ".join(f"{x['agente']}: {x.get('error')}" for x in exhausted)[:1000])
            agents = [db.query(Agent).filter(Agent.slug == x["agente"]).first() for x in exhausted]
            _notify_supervisors(db, msg, "fallo", f"No se pudo entregar {msg.code}",
                                "; ".join(f"{x['agente']}: {x.get('error')}" for x in exhausted)[:1500],
                                agents=agents)
        else:
            msg.status = MSG_QUEUED  # reintento en el siguiente barrido
            _log(msg, "reintento programado", "CWP")
    db.commit()
    return msg


def _claim(db: Session, msg_id: str) -> bool:
    res = db.execute(
        update(BusMessage)
        .where(BusMessage.id == msg_id, BusMessage.status == MSG_QUEUED)
        .values(status=MSG_DELIVERING, attempts=BusMessage.attempts + 1, updated_at=_now())
        .execution_options(synchronize_session=False)
    )
    db.commit()
    return (res.rowcount or 0) == 1


def _submit(tenant_id: str, msg_id: str) -> bool:
    with _inflight_lock:
        if msg_id in _inflight:
            return False
        _inflight.add(msg_id)
    from app.services.runtime_quota import run_in_slot

    _executor.submit(contextvars.copy_context().run, run_in_slot, tenant_id, _execute, tenant_id, msg_id)
    return True


_SWEEP_EVERY_S = 30.0
_last_sweep = 0.0


def dispatch_pending(db: Session, now: datetime | None = None, *, limit: int = 10) -> int:
    """Ticker / señal de Redis (por empresa): caduca, recupera colgados y lanza la cola."""
    from app.core.tenancy import require_tenant_id

    tid = require_tenant_id()
    now = now or _now()
    # Caducar/recuperar cuesta dos barridos por llamada; con una señal por mensaje
    # se repetirían en bucle. Bastan unas veces por minuto (la caducidad es en segundos
    # y lo colgado en minutos).
    global _last_sweep
    if time.monotonic() - _last_sweep >= _SWEEP_EVERY_S:
        _last_sweep = time.monotonic()
        expired = (
            db.query(BusMessage)
            .filter(BusMessage.status.in_((MSG_QUEUED, MSG_HELD, MSG_PENDING_APPROVAL)),
                    BusMessage.expires_at.isnot(None), BusMessage.expires_at < now)
            .all()
        )
        for m in expired:
            m.status = MSG_EXPIRED
            _log(m, "caducado", "CWP")
        stale = (
            db.query(BusMessage)
            .filter(BusMessage.status == MSG_DELIVERING, BusMessage.updated_at < now - STALE_AFTER)
            .all()
        )
        for m in stale:
            with _inflight_lock:
                busy = str(m.id) in _inflight
            if not busy:
                m.status = MSG_QUEUED
                _log(m, "recuperado", "CWP", "La entrega se quedó colgada; se reintenta")
        if expired or stale:
            db.commit()
    paused = {c.slug for c in db.query(BusChannel).filter(BusChannel.paused.is_(True)).all()}
    q = db.query(BusMessage).filter(BusMessage.status == MSG_QUEUED)
    rows = q.order_by(BusMessage.created_at).limit(200).all()
    from app.core.tenancy import current_department_id

    cur = current_department_id()
    if cur:  # cada departamento entrega lo que va dirigido a él
        rows = [m for m in rows if message_department(m) in (None, str(cur))]
    order = {"alta": 0, "normal": 1, "baja": 2}
    rows.sort(key=lambda m: (order.get(m.priority, 1), m.created_at))
    launched = 0
    from app.services.runtime_quota import has_capacity

    for m in rows:
        if launched >= limit or not has_capacity(tid):
            break
        if m.channel and m.channel in paused:
            continue
        if _claim(db, str(m.id)) and _submit(tid, str(m.id)):
            launched += 1
    return launched


# ─────────────────────────── Redis Streams ───────────────────────────

_redis = None
_redis_lock = threading.Lock()
_listener: threading.Thread | None = None
_stop = threading.Event()


def _redis_client():
    global _redis
    if not getattr(settings, "BUS_REDIS_ENABLED", True):
        return None
    with _redis_lock:
        if _redis is None:
            try:
                import redis

                _redis = redis.from_url(settings.REDIS_URL, socket_timeout=10, socket_connect_timeout=3,
                                        decode_responses=True)
            except Exception as exc:  # noqa: BLE001
                logger.info("Bus sin Redis: se usará el barrido del ticker", extra_data={"error": str(exc)})
                return None
        return _redis


def signal(tenant_id: str, msg_id: str) -> bool:
    """Avisa al despachador por Redis Streams (si está). Nunca falla."""
    r = _redis_client()
    if r is None:
        return False
    try:
        r.xadd(STREAM_KEY, {"t": str(tenant_id), "m": str(msg_id)}, maxlen=10000, approximate=True)
        return True
    except Exception as exc:  # noqa: BLE001
        logger.info("No se pudo señalizar el bus en Redis", extra_data={"error": str(exc)})
        return False


def kick(db: Session, msg: BusMessage | None = None) -> None:
    """Tras publicar o liberar: commit, señal por Redis y despacho inmediato (best effort)."""
    from app.core.tenancy import require_tenant_id

    try:
        db.commit()
        tid = require_tenant_id()
        if msg is not None:
            signal(tid, str(msg.id))
        dispatch_pending(db)
    except Exception as exc:  # noqa: BLE001
        logger.warning("No se pudo despachar el bus al momento", extra_data={"error": str(exc)})


def _listen_loop() -> None:
    from app.core.database import SessionLocal
    from app.core.tenancy import tenant_scope

    consumer = f"api-{uuid.uuid4().hex[:8]}"
    created = False
    while not _stop.is_set():
        r = _redis_client()
        if r is None:
            _stop.wait(30)
            continue
        try:
            if not created:
                try:
                    r.xgroup_create(STREAM_KEY, STREAM_GROUP, id="$", mkstream=True)
                except Exception as exc:  # noqa: BLE001 — BUSYGROUP: ya existe
                    if "BUSYGROUP" not in str(exc):
                        raise
                created = True
            resp = r.xreadgroup(STREAM_GROUP, consumer, {STREAM_KEY: ">"}, count=20, block=5000)
            tenants: set[str] = set()
            ids: list[str] = []
            for _stream, entries in resp or []:
                for entry_id, fields in entries:
                    ids.append(entry_id)
                    if fields.get("t"):
                        tenants.add(fields["t"])
            for tid in tenants:
                with tenant_scope(tid):
                    db = SessionLocal()
                    try:
                        dispatch_pending(db)
                    except Exception as exc:  # noqa: BLE001
                        db.rollback()
                        logger.warning("Fallo despachando el bus", extra_data={"error": str(exc)})
                    finally:
                        db.close()
            if ids:
                r.xack(STREAM_KEY, STREAM_GROUP, *ids)
        except Exception as exc:  # noqa: BLE001
            logger.info("Escucha del bus en Redis interrumpida; reintento", extra_data={"error": str(exc)})
            created = False
            _stop.wait(10)


def start_bus_listener() -> None:
    global _listener
    if not getattr(settings, "RUNS_TICKER_ENABLED", True) or not getattr(settings, "BUS_REDIS_ENABLED", True):
        return
    if _listener and _listener.is_alive():
        return
    _stop.clear()
    _listener = threading.Thread(target=_listen_loop, name="cwp-bus-listener", daemon=True)
    _listener.start()


def stop_bus_listener() -> None:
    _stop.set()


# ─────────────────────────── salida para la API ───────────────────────────


def message_out(m: BusMessage, *, full: bool = False) -> dict[str, Any]:
    out = {
        "id": str(m.id),
        "codigo": m.code,
        "canal": m.channel,
        "de": {"tipo": m.sender_kind, "ref": m.sender_ref, "nombre": m.sender_label},
        "para": m.recipient,
        "tipo": m.kind,
        "asunto": m.subject,
        "extracto": (m.body or "")[:240],
        "hilo": m.thread_id,
        "en_respuesta_a": str(m.reply_to_id) if m.reply_to_id else None,
        "prioridad": m.priority,
        "estado": m.status,
        "retenido_por": m.held_reason,
        "saltos": m.hops,
        "entregas": [
            {k: d.get(k) for k in ("agente", "nombre", "estado", "intentos", "en", "error", "sesion", "departamento")}
            for d in (m.deliveries or [])
        ],
        "entre_departamentos": bool(m.target_department_id),
        "departamento_origen": str(m.department_id) if m.department_id else None,
        "departamento_destino": str(m.target_department_id) if m.target_department_id else None,
        "creado": _iso(m.created_at),
        "actualizado": _iso(m.updated_at),
        "entregado": _iso(m.delivered_at),
        "caduca": _iso(m.expires_at),
    }
    if full:
        out["cuerpo"] = m.body
        out["datos"] = m.data
        out["historial"] = m.history or []
        out["entregas"] = list(m.deliveries or [])
    return out


def channel_out(db: Session, c: BusChannel) -> dict[str, Any]:
    counts = dict(
        db.query(BusMessage.status, func.count(BusMessage.id))
        .filter(BusMessage.channel == c.slug)
        .group_by(BusMessage.status)
        .all()
    )
    return {
        "id": str(c.id),
        "slug": c.slug,
        "nombre": c.name,
        "descripcion": c.description,
        "suscriptores": list(c.subscribers or []),
        "requiere_aprobacion": bool(c.requires_approval),
        "pausado": bool(c.paused),
        "mensajes": sum(counts.values()),
        "abiertos": sum(v for k, v in counts.items() if k in MSG_OPEN),
        "creado": _iso(c.created_at),
    }


def summary(db: Session) -> dict[str, Any]:
    since = _now() - timedelta(hours=24)
    by_status = dict(db.query(BusMessage.status, func.count(BusMessage.id)).group_by(BusMessage.status).all())
    last24 = db.query(func.count(BusMessage.id)).filter(BusMessage.created_at >= since).scalar() or 0
    delivered24 = (
        db.query(func.count(BusMessage.id))
        .filter(BusMessage.status == MSG_DELIVERED, BusMessage.delivered_at >= since)
        .scalar()
        or 0
    )
    threads = (
        db.query(func.count(func.distinct(BusMessage.thread_id)))
        .filter(BusMessage.created_at >= since)
        .scalar()
        or 0
    )
    listening = set()
    for c in db.query(BusChannel).all():
        listening.update(c.subscribers or [])
    r = _redis_client()
    redis_ok = False
    if r is not None:
        try:
            redis_ok = bool(r.ping())
        except Exception:  # noqa: BLE001
            redis_ok = False
    return {
        "por_estado": by_status,
        "en_cola": by_status.get(MSG_QUEUED, 0) + by_status.get(MSG_DELIVERING, 0),
        "pendientes_aprobacion": by_status.get(MSG_PENDING_APPROVAL, 0),
        "retenidos": by_status.get(MSG_HELD, 0),
        "errores": by_status.get(MSG_ERROR, 0),
        "mensajes_24h": last24,
        "entregados_24h": delivered24,
        "hilos_24h": threads,
        "agentes_escuchando": sorted(listening),
        "canales": db.query(func.count(BusChannel.id)).scalar() or 0,
        "redis": redis_ok,
        "guardarrailes": {
            "max_saltos": MAX_HOPS,
            "max_mensajes_hilo": MAX_THREAD_MESSAGES,
            "max_por_agente_minuto": MAX_PER_AGENT_PER_MINUTE,
            "presupuesto_tokens_hilo": THREAD_TOKEN_BUDGET,
            "intentos": MAX_ATTEMPTS,
        },
    }


def list_messages(db: Session, *, channel: str | None = None, status: str | None = None, agent: str | None = None,
                  thread: str | None = None, q: str | None = None, direct: bool = False,
                  since: datetime | None = None, limit: int = 100) -> list[BusMessage]:
    query = db.query(BusMessage)
    if channel:
        query = query.filter(BusMessage.channel == channel)
    if direct:
        query = query.filter(BusMessage.channel.is_(None))
    if status:
        statuses = [s for s in status.split(",") if s]
        query = query.filter(BusMessage.status.in_(statuses))
    if thread:
        query = query.filter(BusMessage.thread_id == thread)
    if since:
        query = query.filter(BusMessage.updated_at > since)
    if agent:
        from sqlalchemy import Text, or_

        needle = json.dumps(agent)
        query = query.filter(or_(BusMessage.sender_ref == agent, BusMessage.recipient == agent,
                                 BusMessage.deliveries.cast(Text).like(f"%{needle}%")))
    if q:
        like = f"%{q.strip()}%"
        from sqlalchemy import or_

        query = query.filter(or_(BusMessage.body.ilike(like), BusMessage.subject.ilike(like),
                                 BusMessage.code.ilike(like), BusMessage.sender_label.ilike(like)))
    return query.order_by(BusMessage.created_at.desc()).limit(limit).all()


def find_message(db: Session, ref: str) -> Optional[BusMessage]:
    ref = (ref or "").strip()
    if not ref:
        return None
    if ref.upper().startswith("MSG-"):
        return db.query(BusMessage).filter(BusMessage.code == ref.upper()).first()
    try:
        return db.get(BusMessage, str(uuid.UUID(ref)))
    except ValueError:
        return None


def agent_queue_counts(db: Session) -> dict[str, dict[str, int]]:
    """Por agente: mensajes pendientes para él y mensajes que está procesando ahora."""
    out: dict[str, dict[str, int]] = {}
    rows = db.query(BusMessage).filter(BusMessage.status.in_(MSG_OPEN)).limit(500).all()
    for m in rows:
        for d in m.deliveries or []:
            slot = out.setdefault(d.get("agente"), {"en_cola": 0, "procesando": 0})
            if m.status == MSG_DELIVERING and d.get("estado") == "pendiente":
                slot["procesando"] += 1
            elif d.get("estado") in ("pendiente", "error"):
                slot["en_cola"] += 1
    return out


def _wait_idle(timeout: float = 30.0) -> None:
    """Tests: espera a que terminen las entregas en curso."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        with _inflight_lock:
            if not _inflight:
                return
        time.sleep(0.05)
