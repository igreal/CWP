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
- en una instalación local (portátil que se apaga), una parada larga abre una **ventana de
  recuperación**: cada tarea recupera su última ejecución perdida aunque sea más vieja que
  ``CATCH_UP``, escalonada como siempre y anunciada en la bandeja del responsable;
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
# Escalonado global (todas las empresas comparten el LLM local): como mucho
# SCHEDULED_MAX_INFLIGHT tareas en vuelo y SCHEDULED_MIN_GAP_S entre lanzamientos.
# Lo que no entra se queda pendiente y sale en barridos siguientes (dentro de CATCH_UP).
_last_launch_mono = 0.0
# Ventana de recuperación tras parada: _recovery_since = último barrido antes de la
# parada; las ejecuciones programadas desde entonces se recuperan durante
# _recovery_until (aunque superen CATCH_UP). Persistente solo en memoria: si el
# worker reinicia durante el drenado, el hueco de barridos reabre la ventana.
_recovery_since: datetime | None = None
_recovery_until: datetime | None = None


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


# ─────────────────────────── CWP 5.0: cola continua y eventos MCP ───────────────────────────
#
# Además de la programación cron, una tarea puede ser:
# - cola continua: {"id", "cada_min": 10, "tarea": "Atiende tu backlog…", "activa": true}
#   El agente revisa su cola de trabajo cada N minutos (sin solaparse consigo mismo).
# - evento MCP:    {"id", "evento": {"mcp": "gmail", "tool": "buscar_correos", "args": {…}},
#                   "cada_min": 5, "tarea": "Clasifica el correo nuevo", "activa": true}
#   Cada N minutos se consulta una tool de lectura del MCP; si el resultado cambia respecto a la
#   última vez (correo nuevo, ticket nuevo, fichero nuevo…), se lanza la tarea con el resultado.

MIN_INTERVAL = 1
MAX_INTERVAL = 24 * 60
_EPOCH = datetime(2020, 1, 1)


def task_kind(task: dict[str, Any]) -> str:
    if isinstance(task.get("evento"), dict):
        return "evento"
    if task.get("cada_min") and not task.get("cron"):
        return "cola"
    return "cron"


def task_interval(task: dict[str, Any]) -> int:
    try:
        n = int(task.get("cada_min") or 0)
    except (TypeError, ValueError):
        n = 0
    return max(MIN_INTERVAL, min(MAX_INTERVAL, n or 15))


def interval_due(minutes: int, now_utc: datetime) -> datetime:
    """Último múltiplo de N minutos (alineado) ≤ ahora, en UTC naive."""
    step = timedelta(minutes=max(1, minutes))
    k = (now_utc - _EPOCH) // step
    return _EPOCH + k * step


def describe_task(task: dict[str, Any]) -> str:
    kind = task_kind(task)
    if kind == "cola":
        return f"cola continua · cada {task_interval(task)} min"
    if kind == "evento":
        ev = task.get("evento") or {}
        return f"al detectar cambios en {ev.get('mcp')}·{ev.get('tool')} (cada {task_interval(task)} min)"
    return describe_cron(task.get("cron") or "")


def validate_event(evento: Any, db: Session | None = None, agent: Agent | None = None) -> dict[str, Any]:
    if not isinstance(evento, dict) or not evento.get("mcp") or not evento.get("tool"):
        raise ScheduleError("El evento necesita mcp y tool")
    args = evento.get("args") or {}
    if not isinstance(args, dict):
        raise ScheduleError("Los argumentos del evento deben ser un objeto")
    out = {"mcp": str(evento["mcp"]).strip(), "tool": str(evento["tool"]).strip(), "args": args}
    if db is not None:
        from app.models.mcp_server import McpServer
        from app.models.mcp_tool import McpTool

        server = db.query(McpServer).filter(McpServer.slug == out["mcp"]).first()
        if server is None:
            raise ScheduleError(f"No existe el conector MCP «{out['mcp']}»")
        tool = db.query(McpTool).filter(McpTool.server_id == server.id,
                                        (McpTool.slug == out["tool"]) | (McpTool.name == out["tool"])).first()
        if tool is None:
            raise ScheduleError(f"El conector {out['mcp']} no tiene la tool «{out['tool']}»")
        if (tool.governance or "") != "read":
            raise ScheduleError("Solo se pueden vigilar tools de lectura (gobernanza «read»)")
    return out


def _event_probe(db: Session, task: dict[str, Any]) -> tuple[str, str]:
    """Consulta la tool del evento. Devuelve (huella, extracto)."""
    import hashlib
    import json

    from app.models.mcp_server import McpServer
    from app.services.mcp_client import call_mcp_tool

    ev = validate_event(task.get("evento"), db)
    server = db.query(McpServer).filter(McpServer.slug == ev["mcp"]).first()
    res = call_mcp_tool(server, ev["tool"], ev["args"])
    raw = json.dumps(res, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest(), raw[:4000]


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
            kind = task_kind(t)
            try:
                if not t.get("activa"):
                    nxt = None
                elif kind == "cron":
                    nxt = next_due(cron, t.get("timezone"), now).isoformat() + "Z"
                else:
                    nxt = (interval_due(task_interval(t), now) + timedelta(minutes=task_interval(t))).isoformat() + "Z"
            except Exception:  # noqa: BLE001
                nxt = None
            out.append({
                "tipo": kind,
                "cada_min": task_interval(t) if kind != "cron" else None,
                "evento": t.get("evento") if kind == "evento" else None,
                "agente": agent.slug,
                "agente_nombre": agent.name,
                "agente_activo": bool(agent.enabled),
                "id": t["id"],
                "cron": cron,
                "cuando": describe_task(t),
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
            if task_kind(task) == "cron":
                st.last_fired_at = previous_due(task["cron"], task.get("timezone"), datetime.utcnow())
            else:
                st.last_fired_at = interval_due(task_interval(task), datetime.utcnow())
            st.last_status = st.last_status or "activada"
    _save_tasks(agent, [task if t["id"] == trigger_id else t for t in tasks])
    db.commit()
    return next(t for t in list_tasks(db) if t["agente"] == agent_slug and t["id"] == trigger_id)


def create_task(db: Session, agent_slug: str, cron: str | None, tarea: str, *, cada_min: int | None = None,
                evento: dict[str, Any] | None = None) -> dict[str, Any]:
    agent = db.query(Agent).filter(Agent.slug == agent_slug).first()
    if agent is None:
        raise ScheduleError("Agente no encontrado")
    text = (tarea or "").strip()
    if not text:
        raise ScheduleError("Describe la tarea")
    tasks = [dict(t) for t in _tasks_of(agent)]
    tid = f"TRG-{uuid.uuid4().hex[:8].upper()}"
    if evento:
        item = {"id": tid, "evento": validate_event(evento, db, agent), "cada_min": task_interval({"cada_min": cada_min}),
                "tarea": text[:2000], "activa": False}
    elif cada_min and not cron:
        item = {"id": tid, "cada_min": task_interval({"cada_min": cada_min}), "tarea": text[:2000], "activa": False}
    else:
        item = {"id": tid, "cron": validate_cron(cron or ""), "timezone": DEFAULT_TZ, "tarea": text[:2000],
                "activa": False}
    tasks.append(item)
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
    kind = task_kind(task)
    head = {"cron": "Tarea programada", "cola": "Cola de trabajo", "evento": "Evento detectado"}[kind]
    extra = ""
    if kind == "evento" and task.get("_evento_extracto"):
        ev = task.get("evento") or {}
        extra = (f"\nNovedades en {ev.get('mcp')}·{ev.get('tool')} (resultado actual, puede estar recortado):\n"
                 f"{task['_evento_extracto']}\n")
    return (
        f"[{head} {task['id']} · {local.strftime('%d/%m/%Y %H:%M')}]\n"
        f"{task.get('tarea') or ''}\n{extra}\n"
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


def _execute(tenant_id: str, agent_id: str, trigger_id: str, due: datetime, extract: str | None = None) -> None:
    from app.core.database import SessionLocal
    from app.core.tenancy import tenant_scope

    key = (agent_id, trigger_id)
    try:
        with tenant_scope(tenant_id):
            db = SessionLocal()
            try:
                agent = db.get(Agent, agent_id)
                task = next((dict(t) for t in _tasks_of(agent) if t["id"] == trigger_id), None) if agent else None
                if task is not None and extract:
                    task["_evento_extracto"] = extract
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


def _submit(tenant_id: str, agent_id: str, trigger_id: str, due: datetime, extract: str | None = None) -> bool:
    key = (agent_id, trigger_id)
    with _inflight_lock:
        if key in _inflight:
            return False
        _inflight.add(key)
    from app.services.runtime_quota import run_in_slot

    ctx = contextvars.copy_context()
    _executor.submit(ctx.run, run_in_slot, tenant_id, _execute, tenant_id, agent_id, trigger_id, due, extract)
    return True


def _claim(db: Session, agent_id: str, trigger_id: str, due: datetime, status: str = "lanzada") -> bool:
    """Reserva la ejecución de `due` (una sola réplica gana)."""
    from sqlalchemy import or_, update

    _ensure_state(db, agent_id, trigger_id)
    db.commit()
    res = db.execute(
        update(AgentScheduleState)
        .where(AgentScheduleState.agent_id == agent_id, AgentScheduleState.trigger_id == trigger_id,
               or_(AgentScheduleState.last_fired_at.is_(None), AgentScheduleState.last_fired_at < due))
        .values(last_fired_at=due, last_status=status, last_error=None, updated_at=datetime.utcnow())
        .execution_options(synchronize_session=False)
    )
    db.commit()
    return (res.rowcount or 0) == 1


# ─────────────────────────── recuperación tras parada ───────────────────────────
#
# El último barrido completado se persiste en platform_runtime_settings (global, no por
# empresa). Si al arrancar el ticker el hueco supera SCHEDULED_RECOVERY_GAP_S, hubo una
# parada (portátil apagado, docker stop…): se abre una ventana en la que cada tarea
# recupera su última ejecución perdida aunque supere CATCH_UP, con el escalonado de
# siempre y un aviso en la bandeja para que la persona sepa lo que está pasando.

_LAST_TICK_KEY = "scheduler_last_tick_at"


def _last_tick_read() -> datetime | None:
    from app.core.database import SessionLocal
    from app.core.tenancy import system_scope
    from app.models.platform_runtime import PLATFORM_RUNTIME_ROW_ID, PlatformRuntimeSettings

    try:
        with system_scope():
            db = SessionLocal()
            try:
                row = db.get(PlatformRuntimeSettings, PLATFORM_RUNTIME_ROW_ID)
                raw = (row.values or {}).get(_LAST_TICK_KEY) if row else None
                return datetime.fromisoformat(raw) if isinstance(raw, str) else None
            finally:
                db.close()
    except Exception:  # noqa: BLE001 — el barrido no debe morir por esto
        return None


def _last_tick_write(now: datetime) -> None:
    from app.core.database import SessionLocal
    from app.core.tenancy import system_scope
    from app.models.platform_runtime import PLATFORM_RUNTIME_ROW_ID, PlatformRuntimeSettings

    try:
        with system_scope():
            db = SessionLocal()
            try:
                row = db.get(PlatformRuntimeSettings, PLATFORM_RUNTIME_ROW_ID)
                if row is None:
                    row = PlatformRuntimeSettings(id=PLATFORM_RUNTIME_ROW_ID, values={})
                    db.add(row)
                row.values = {**(row.values or {}), _LAST_TICK_KEY: now.isoformat()}
                db.commit()
            finally:
                db.close()
    except Exception:  # noqa: BLE001
        logger.warning("No se pudo persistir el latido del planificador")


def note_tick_start(now: datetime | None = None) -> None:
    """Detecta parada comparando con el último barrido persistido y abre la ventana de
    recuperación. Se llama al inicio de cada barrido del ticker."""
    global _recovery_since, _recovery_until
    from app.core.config import settings

    now = now or datetime.utcnow()
    if _recovery_since is not None and _recovery_until is not None and now < _recovery_until:
        return  # ventana de drenado aún abierta
    _recovery_since, _recovery_until = None, None
    last = _last_tick_read()
    if last is None or now - last < timedelta(seconds=max(60, int(settings.SCHEDULED_RECOVERY_GAP_S))):
        return
    _recovery_since = last
    _recovery_until = now + timedelta(minutes=max(1, int(settings.SCHEDULED_RECOVERY_DRAIN_MIN)))
    logger.warning("CWP se reanuda tras una parada: recuperando tareas programadas perdidas",
                   extra_data={"parado_desde": last.isoformat(), "hueco_h": round((now - last).total_seconds() / 3600, 2)})


def note_tick_end(now: datetime | None = None) -> None:
    """Persiste la hora del barrido completado (referencia para detectar la próxima parada)."""
    _last_tick_write(now or datetime.utcnow())


def _recovery_active(now: datetime) -> bool:
    return _recovery_since is not None and _recovery_until is not None and now < _recovery_until


def _due_of(task: dict[str, Any], now: datetime) -> datetime | None:
    if task_kind(task) == "cron":
        if not task.get("cron"):
            return None
        try:
            return previous_due(task["cron"], task.get("timezone"), now)
        except Exception:  # noqa: BLE001
            return None
    return interval_due(task_interval(task), now)


def _recoverable(task: dict[str, Any], due: datetime, now: datetime) -> bool:
    """La ejecución `due` es recuperable: reciente (CATCH_UP) o perdida durante la parada."""
    if now - due <= CATCH_UP:
        return True
    return (
        _recovery_since is not None
        and due >= _recovery_since
        and now - due <= timedelta(days=max(1, int(_settings().SCHEDULED_RECOVERY_MAX_AGE_D)))
    )


def _settings():
    from app.core.config import settings

    return settings


def _missed_dues(db: Session, now: datetime) -> list[tuple[Agent, dict[str, Any], datetime]]:
    """Tareas activas con una ejecución programada perdida (la última) aún no lanzada."""
    out = []
    for agent in db.query(Agent).filter(Agent.enabled.is_(True)).all():
        for task in _tasks_of(agent):
            if not task.get("activa"):
                continue
            due = _due_of(task, now)
            if due is None or not _recoverable(task, due, now):
                continue
            st = _state(db, str(agent.id), task["id"])
            if st is not None and st.last_fired_at is not None and st.last_fired_at < due:
                out.append((agent, task, due))
    return out


def _notify_recovery(db: Session, tenant_id: str, missed: list[tuple[Agent, dict[str, Any], datetime]], now: datetime) -> None:
    """Un aviso por empresa+departamento y por parada: dedupe por ventana de recuperación."""
    from app.core.tenancy import current_department_id
    from app.services import notices as N

    cfg = _settings()
    did = current_department_id() or "general"
    since = _recovery_since.replace(tzinfo=timezone.utc).astimezone(_tz(DEFAULT_TZ)) if _recovery_since else now
    gap = now - _recovery_since if _recovery_since else timedelta(0)
    horas, minutos = divmod(int(gap.total_seconds()) // 60, 60)
    duracion = f"{horas} h {minutos} min" if horas else f"{minutos} min"
    lineas = [
        f"· {a.name} — «{(t.get('tarea') or '')[:80]}» (programada "
        f"{d.replace(tzinfo=timezone.utc).astimezone(_tz(t.get('timezone'))).strftime('%d/%m %H:%M')})"
        for a, t, d in missed[:15]
    ]
    if len(missed) > 15:
        lineas.append(f"· … y {len(missed) - 15} más")
    N.safe_notify(
        db, kind="aviso", source="sistema", routing=["admin"],
        title=f"CWP se reanuda tras una parada · {len(missed)} tarea(s) programada(s) pendientes",
        body=(
            f"CWP estuvo parado desde el {since.strftime('%d/%m/%Y %H:%M')} ({duracion}). "
            "Recupero la última ejecución perdida de cada tarea, escalonadas para no saturar "
            f"(máx {cfg.SCHEDULED_MAX_INFLIGHT} a la vez, ~{cfg.SCHEDULED_MIN_GAP_S}s entre lanzamientos):\n\n"
            + "\n".join(lineas)
        ),
        dedupe_key=f"catchup:{tenant_id}:{did}:{_recovery_since.isoformat() if _recovery_since else ''}",
    )


def _stagger_ok() -> bool:
    import time

    from app.core.config import settings

    with _inflight_lock:
        inflight = len(_inflight)
    if inflight >= max(1, int(settings.SCHEDULED_MAX_INFLIGHT)):
        return False
    return time.monotonic() - _last_launch_mono >= max(0, int(settings.SCHEDULED_MIN_GAP_S))


def _mark_launch() -> None:
    import time

    global _last_launch_mono
    _last_launch_mono = time.monotonic()


def fire_due_tasks(db: Session, now: datetime | None = None) -> int:
    """Llamado por el ticker dentro del contexto de una empresa y departamento."""
    from app.core.tenancy import require_tenant_id
    from app.services.runtime_quota import has_capacity

    now = now or datetime.utcnow()
    tid = require_tenant_id()
    if _recovery_active(now):
        missed = _missed_dues(db, now)
        if missed:
            _notify_recovery(db, tid, missed, now)
            db.commit()
    fired = 0
    for agent in db.query(Agent).filter(Agent.enabled.is_(True)).all():
        for task in _tasks_of(agent):
            if not task.get("activa"):
                continue
            kind = task_kind(task)
            due = _due_of(task, now)
            if due is None or not _recoverable(task, due, now):
                continue
            recovering = _recovery_since is not None and due >= _recovery_since and now - due > CATCH_UP
            st = _state(db, str(agent.id), task["id"])
            if st is None or st.last_fired_at is None:
                # Primera vez que el planificador ve esta tarea: empieza en la próxima hora, sin recuperar.
                st = st or _ensure_state(db, str(agent.id), task["id"])
                st.last_fired_at, st.last_status = due, st.last_status or "activada"
                db.commit()
                continue
            if st.last_fired_at >= due:
                continue
            with _inflight_lock:
                busy = (str(agent.id), task["id"]) in _inflight
            if busy:
                continue  # la cola continua no se solapa consigo misma
            if not has_capacity(tid):
                return fired  # cuota de concurrencia de la empresa: el resto, en el siguiente barrido
            if not _stagger_ok():
                return fired  # escalonado global: el resto, en el siguiente barrido
            extract = None
            if kind == "evento":
                try:
                    fp, extract = _event_probe(db, task)
                except Exception as exc:  # noqa: BLE001
                    st.last_fired_at, st.last_status, st.last_error = due, "error", f"Evento: {exc}"[:1000]
                    db.commit()
                    continue
                if st.cursor is None:
                    st.cursor, st.last_fired_at, st.last_status = fp, due, "vigilando"
                    db.commit()
                    continue
                if st.cursor == fp:
                    st.last_fired_at = due
                    db.commit()
                    continue
                st.cursor = fp
                db.commit()
            if _claim(db, str(agent.id), task["id"], due, status="recuperada" if recovering else "lanzada") \
                    and _submit(tid, str(agent.id), task["id"], due, extract):
                _mark_launch()
                fired += 1
                logger.info("Tarea de agente lanzada",
                            extra_data={"agente": agent.slug, "tarea": task["id"], "tipo": kind,
                                        "recuperada": recovering})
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
