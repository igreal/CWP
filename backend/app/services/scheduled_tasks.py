"""Tareas programadas de los agentes.

La definición vive en ``agent.trigger_config["programadas"]``:

    [{"id": "TRG-DW01-CORREO-MANANA", "cron": "30 8 * * 1-5", "timezone": "Europe/Madrid",
      "tarea": "Clasificar el correo entrante…", "activa": false}]

Cada minuto, el ticker (por empresa) busca las tareas activas cuya hora ha llegado y abre una
**consulta** del agente en el inbox de su responsable con el texto de la tarea. El agente trabaja
con sus permisos habituales: lo que tenga efecto externo queda pendiente de aprobación humana.

Garantías:
- una sola ejecución por hora programada aunque haya varias réplicas (compare-and-set en BD);
- si CWP estuvo parado, solo se recupera la última ejecución perdida dentro de ``CATCH_UP``;
- la conversación con el modelo corre en un hilo aparte (no bloquea el ticker) y en el contexto
  de la empresa.
"""
from __future__ import annotations

import contextvars
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.core.logger import get_logger
from app.models.agent import Agent
from app.models.agent_schedule import AgentScheduleState

logger = get_logger(__name__)

DEFAULT_TZ = "Europe/Madrid"
CATCH_UP = timedelta(hours=6)
_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="cwp-programadas")
_inflight: set[tuple[str, str]] = set()
_inflight_lock = threading.Lock()


class ScheduleError(ValueError):
    pass


class TaskRunError(RuntimeError):
    """La consulta se abrió pero el agente terminó con error (p. ej. modelo no disponible)."""

    def __init__(self, session_id: str, message: str):
        super().__init__(message)
        self.session_id = session_id


# ─────────────────────────── cron ───────────────────────────


def _tz(name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(name or DEFAULT_TZ)
    except Exception:  # noqa: BLE001
        return ZoneInfo(DEFAULT_TZ)


def validate_cron(expr: str) -> str:
    from croniter import croniter

    expr = " ".join((expr or "").split())
    if len(expr.split(" ")) != 5 or not croniter.is_valid(expr):
        raise ScheduleError("Expresión cron no válida (5 campos: minuto hora día mes día-semana).")
    return expr


def previous_due(cron: str, tz: str | None, now_utc: datetime) -> datetime:
    """Última hora programada ≤ ahora, en UTC naive."""
    from croniter import croniter

    zone = _tz(tz)
    local_now = now_utc.replace(tzinfo=timezone.utc).astimezone(zone)
    prev = croniter(cron, local_now).get_prev(datetime)
    return prev.astimezone(timezone.utc).replace(tzinfo=None)


def next_due(cron: str, tz: str | None, now_utc: datetime) -> datetime:
    from croniter import croniter

    zone = _tz(tz)
    local_now = now_utc.replace(tzinfo=timezone.utc).astimezone(zone)
    nxt = croniter(cron, local_now).get_next(datetime)
    return nxt.astimezone(timezone.utc).replace(tzinfo=None)


def describe_cron(cron: str) -> str:
    """Texto breve en español para los casos habituales."""
    try:
        m, h, dom, mon, dow = cron.split()
    except ValueError:
        return cron
    dias = {"1-5": "de lunes a viernes", "*": "todos los días", "1": "los lunes", "2": "los martes",
            "3": "los miércoles", "4": "los jueves", "5": "los viernes", "6": "los sábados", "0": "los domingos"}
    if m.isdigit() and h.isdigit():
        hora = f"{int(h):02d}:{int(m):02d}"
        if dom == "*" and mon == "*" and dow in dias:
            return f"{dias[dow]} a las {hora}"
        if dom.isdigit() and mon == "*" and dow == "*":
            return f"el día {dom} de cada mes a las {hora}"
    return cron


# ─────────────────────────── definición ───────────────────────────


def _tasks_of(agent: Agent) -> list[dict[str, Any]]:
    tc = agent.trigger_config if isinstance(agent.trigger_config, dict) else {}
    return [t for t in (tc.get("programadas") or []) if isinstance(t, dict) and t.get("id")]


def _save_tasks(agent: Agent, tasks: list[dict[str, Any]]) -> None:
    tc = dict(agent.trigger_config or {}) if isinstance(agent.trigger_config, dict) else {}
    tc["programadas"] = tasks
    agent.trigger_config = tc
    flag_modified(agent, "trigger_config")


def _state(db: Session, agent_id: str, trigger_id: str) -> Optional[AgentScheduleState]:
    return (
        db.query(AgentScheduleState)
        .filter(AgentScheduleState.agent_id == agent_id, AgentScheduleState.trigger_id == trigger_id)
        .first()
    )


def _ensure_state(db: Session, agent_id: str, trigger_id: str) -> AgentScheduleState:
    st = _state(db, agent_id, trigger_id)
    if st is None:
        st = AgentScheduleState(agent_id=agent_id, trigger_id=trigger_id)
        db.add(st)
        db.flush()
    return st


def list_tasks(db: Session) -> list[dict[str, Any]]:
    now = datetime.utcnow()
    states = {(str(s.agent_id), s.trigger_id): s for s in db.query(AgentScheduleState).all()}
    out = []
    for agent in db.query(Agent).order_by(Agent.name).all():
        for t in _tasks_of(agent):
            st = states.get((str(agent.id), t["id"]))
            cron = t.get("cron") or ""
            try:
                nxt = next_due(cron, t.get("timezone"), now).isoformat() + "Z" if t.get("activa") else None
            except Exception:  # noqa: BLE001
                nxt = None
            out.append({
                "agente": agent.slug,
                "agente_nombre": agent.name,
                "agente_activo": bool(agent.enabled),
                "id": t["id"],
                "cron": cron,
                "cuando": describe_cron(cron),
                "zona": t.get("timezone") or DEFAULT_TZ,
                "tarea": t.get("tarea") or "",
                "activa": bool(t.get("activa")),
                "proxima": nxt,
                "ultima": (st.last_run_at.isoformat() + "Z") if st and st.last_run_at else None,
                "estado": st.last_status if st else None,
                "error": st.last_error if st else None,
                "consulta": str(st.last_session_id) if st and st.last_session_id else None,
            })
    return out


def _find(db: Session, agent_slug: str, trigger_id: str) -> tuple[Agent, list[dict[str, Any]], dict[str, Any]]:
    agent = db.query(Agent).filter(Agent.slug == agent_slug).first()
    if agent is None:
        raise ScheduleError("Agente no encontrado")
    tasks = [dict(t) for t in _tasks_of(agent)]
    task = next((t for t in tasks if t["id"] == trigger_id), None)
    if task is None:
        raise ScheduleError("Tarea no encontrada")
    return agent, tasks, task


def update_task(db: Session, agent_slug: str, trigger_id: str, *, activa: bool | None = None,
                cron: str | None = None, tarea: str | None = None) -> dict[str, Any]:
    agent, tasks, task = _find(db, agent_slug, trigger_id)
    if cron is not None:
        task["cron"] = validate_cron(cron)
    if tarea is not None:
        text = tarea.strip()
        if not text:
            raise ScheduleError("La tarea no puede quedar vacía")
        task["tarea"] = text[:2000]
    if activa is not None:
        task["activa"] = bool(activa)
        if activa:
            # Al activar no se «recupera» lo pasado: la primera ejecución será la próxima hora.
            st = _ensure_state(db, str(agent.id), trigger_id)
            st.last_fired_at = previous_due(task["cron"], task.get("timezone"), datetime.utcnow())
            st.last_status = st.last_status or "activada"
    _save_tasks(agent, [task if t["id"] == trigger_id else t for t in tasks])
    db.commit()
    return next(t for t in list_tasks(db) if t["agente"] == agent_slug and t["id"] == trigger_id)


def create_task(db: Session, agent_slug: str, cron: str, tarea: str) -> dict[str, Any]:
    agent = db.query(Agent).filter(Agent.slug == agent_slug).first()
    if agent is None:
        raise ScheduleError("Agente no encontrado")
    text = (tarea or "").strip()
    if not text:
        raise ScheduleError("Describe la tarea")
    tasks = [dict(t) for t in _tasks_of(agent)]
    tid = f"TRG-{uuid.uuid4().hex[:8].upper()}"
    tasks.append({"id": tid, "cron": validate_cron(cron), "timezone": DEFAULT_TZ, "tarea": text[:2000], "activa": False})
    _save_tasks(agent, tasks)
    db.commit()
    return next(t for t in list_tasks(db) if t["agente"] == agent_slug and t["id"] == tid)


def delete_task(db: Session, agent_slug: str, trigger_id: str) -> None:
    agent, tasks, _ = _find(db, agent_slug, trigger_id)
    _save_tasks(agent, [t for t in tasks if t["id"] != trigger_id])
    st = _state(db, str(agent.id), trigger_id)
    if st is not None:
        db.delete(st)
    db.commit()


# ─────────────────────────── ejecución ───────────────────────────


def _responsible_user(db: Session, agent: Agent):
    from app.core.tenancy import current_tenant_id
    from app.models.tenant import Tenant
    from app.models.user import User

    if agent.owner_user_id:
        u = db.get(User, agent.owner_user_id)
        if u is not None and u.is_active:
            return u
    tid = current_tenant_id()
    t = db.get(Tenant, tid) if tid else None
    if t is not None and t.owner_user_id:
        u = db.get(User, t.owner_user_id)
        if u is not None and u.is_active:
            return u
    return None


def _prompt(task: dict[str, Any], due: datetime) -> str:
    local = due.replace(tzinfo=timezone.utc).astimezone(_tz(task.get("timezone")))
    return (
        f"[Tarea programada {task['id']} · {local.strftime('%d/%m/%Y %H:%M')}]\n"
        f"{task.get('tarea') or ''}\n\n"
        "Ejecútala ahora con tus herramientas y procedimientos. Al terminar, resume qué has hecho, "
        "qué queda pendiente de aprobación y qué necesita a una persona."
    )


def run_task_now(db: Session, agent: Agent, task: dict[str, Any], due: datetime) -> str:
    """Abre la consulta y ejecuta el turno del agente (bloqueante). Devuelve el id de la consulta."""
    from app.models.conversation import ConversationMessage, ConversationSession
    from app.services.inbox_service import build_welcome_html, send_message
    from app.services.inbox_helpers import new_correlation_id

    user = _responsible_user(db, agent)
    if user is None:
        raise ScheduleError("El agente no tiene responsable activo a quien dejar el resultado")
    session = ConversationSession(
        correlation_id=new_correlation_id(), user_id=user.id, agent_id=agent.id, status="new",
    )
    db.add(session)
    db.flush()
    db.add(ConversationMessage(session_id=session.id, role="agent", content_html=build_welcome_html(agent)))
    db.commit()
    db.refresh(session)
    send_message(db, session, user, _prompt(task, due))
    from app.models.audit_event import AuditEvent

    last = (
        db.query(AuditEvent)
        .filter(AuditEvent.session_id == session.id, AuditEvent.actor_type == "agent")
        .order_by(AuditEvent.created_at.desc())
        .first()
    )
    if last is not None and (last.result or "OK").upper() not in ("OK", "PENDIENTE", "PENDING"):
        raise TaskRunError(str(session.id), last.detail or "El agente no pudo completar la tarea")
    return str(session.id)


def _execute(tenant_id: str, agent_id: str, trigger_id: str, due: datetime) -> None:
    from app.core.database import SessionLocal
    from app.core.tenancy import tenant_scope

    key = (agent_id, trigger_id)
    try:
        with tenant_scope(tenant_id):
            db = SessionLocal()
            try:
                agent = db.get(Agent, agent_id)
                task = next((t for t in _tasks_of(agent) if t["id"] == trigger_id), None) if agent else None
                st = _ensure_state(db, agent_id, trigger_id)
                st.last_run_at = datetime.utcnow()
                db.commit()
                if agent is None or task is None:
                    st.last_status, st.last_error = "omitida", "La tarea ya no existe"
                    db.commit()
                    return
                try:
                    sid = run_task_now(db, agent, task, due)
                    st = _ensure_state(db, agent_id, trigger_id)
                    st.last_status, st.last_error, st.last_session_id = "ok", None, sid
                except TaskRunError as exc:
                    db.rollback()
                    st = _ensure_state(db, agent_id, trigger_id)
                    st.last_status, st.last_error, st.last_session_id = "error", str(exc)[:1000], exc.session_id
                except Exception as exc:  # noqa: BLE001
                    db.rollback()
                    st = _ensure_state(db, agent_id, trigger_id)
                    st.last_status, st.last_error = "error", str(exc)[:1000]
                    logger.warning("Tarea programada con error",
                                   extra_data={"agente": agent.slug, "tarea": trigger_id, "error": str(exc)})
                if st.last_status == "error":
                    # CWP 3.2: el fallo llega a la bandeja del responsable del agente.
                    from app.services import notices as N

                    N.safe_notify(
                        db, kind="fallo", title=f"Tarea programada fallida · {agent.name}",
                        body=f"{task.get('tarea', '')[:300]}\n\nError: {st.last_error}", agent=agent,
                        user_ids=N.agent_owner_ids(db, agent), routing=["admin"], source="sistema",
                        link={"tipo": "tarea", "id": trigger_id}, dedupe_key=f"task:{agent_id}:{trigger_id}",
                    )
                db.commit()
            finally:
                db.close()
    finally:
        with _inflight_lock:
            _inflight.discard(key)


def _submit(tenant_id: str, agent_id: str, trigger_id: str, due: datetime) -> bool:
    key = (agent_id, trigger_id)
    with _inflight_lock:
        if key in _inflight:
            return False
        _inflight.add(key)
    ctx = contextvars.copy_context()
    _executor.submit(ctx.run, _execute, tenant_id, agent_id, trigger_id, due)
    return True


def _claim(db: Session, agent_id: str, trigger_id: str, due: datetime) -> bool:
    """Reserva la ejecución de `due` (una sola réplica gana)."""
    from sqlalchemy import or_, update

    _ensure_state(db, agent_id, trigger_id)
    db.commit()
    res = db.execute(
        update(AgentScheduleState)
        .where(AgentScheduleState.agent_id == agent_id, AgentScheduleState.trigger_id == trigger_id,
               or_(AgentScheduleState.last_fired_at.is_(None), AgentScheduleState.last_fired_at < due))
        .values(last_fired_at=due, last_status="lanzada", last_error=None, updated_at=datetime.utcnow())
        .execution_options(synchronize_session=False)
    )
    db.commit()
    return (res.rowcount or 0) == 1


def fire_due_tasks(db: Session, now: datetime | None = None) -> int:
    """Llamado por el ticker dentro del contexto de una empresa."""
    from app.core.tenancy import require_tenant_id

    now = now or datetime.utcnow()
    tid = require_tenant_id()
    fired = 0
    for agent in db.query(Agent).filter(Agent.enabled.is_(True)).all():
        for task in _tasks_of(agent):
            if not task.get("activa") or not task.get("cron"):
                continue
            try:
                due = previous_due(task["cron"], task.get("timezone"), now)
            except Exception:  # noqa: BLE001
                continue
            if now - due > CATCH_UP:
                continue
            st = _state(db, str(agent.id), task["id"])
            if st is None or st.last_fired_at is None:
                # Primera vez que el planificador ve esta tarea: empieza en la próxima hora, sin recuperar.
                st = st or _ensure_state(db, str(agent.id), task["id"])
                st.last_fired_at, st.last_status = due, st.last_status or "activada"
                db.commit()
                continue
            if st.last_fired_at >= due:
                continue
            if _claim(db, str(agent.id), task["id"], due) and _submit(tid, str(agent.id), task["id"], due):
                fired += 1
                logger.info("Tarea programada lanzada", extra_data={"agente": agent.slug, "tarea": task["id"]})
    return fired


def run_now(db: Session, agent_slug: str, trigger_id: str) -> None:
    """«Ejecutar ahora» desde la consola (no altera la programación)."""
    from app.core.tenancy import require_tenant_id

    agent, _, _ = _find(db, agent_slug, trigger_id)
    if not agent.enabled:
        raise ScheduleError("El agente está detenido")
    st = _ensure_state(db, str(agent.id), trigger_id)
    st.last_status, st.last_error = "lanzada", None
    db.commit()
    if not _submit(require_tenant_id(), str(agent.id), trigger_id, datetime.utcnow()):
        raise ScheduleError("Esta tarea ya se está ejecutando")
