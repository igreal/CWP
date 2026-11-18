"""Ciclo de vida de ejecuciones de agente: lanzar, aportar datos, aprobar, abortar, despertar."""
from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session, joinedload
from sqlalchemy.orm.attributes import flag_modified

from app.core.logger import get_logger
from app.models.agent import Agent
from app.models.agent_run import (
    RUN_ACTIVE_STATUSES,
    RUN_STATUS_ABORTED,
    RUN_STATUS_ESCALATED,
    RUN_STATUS_FAILED,
    RUN_STATUS_PAUSED,
    RUN_STATUS_PENDING_CLOSE,
    RUN_STATUS_RUNNING,
    RUN_STATUS_SLEEPING,
    RUN_STATUS_WAITING_APPROVAL,
    RUN_STATUS_WAITING_INPUT,
    AgentRun,
    AgentRunApproval,
    AgentRunStep,
)
from app.models.user import User
from app.services.agent_run_engine import (
    RunBusyError,
    RunStateError,
    acquire_lease,
    add_step,
    advance_run,
    agent_is_executable,
    iter_advance_run,
    audit_run,
    close_run,
    release_lease,
    resolve_run_inbox_items,
    run_max_turns,
    unknown_precondition_tools,
)
from app.services.inbox_helpers import new_correlation_id
from app.services.inbox_service import _user_short_label
from app.services.run_file_service import list_run_files, run_file_out
from app.services.run_trace_service import init_run_trace, record_advance_end, record_human_event
from app.services.untrusted_input import sanitize_untrusted_json, sanitize_untrusted_text
from app.services.sonny import sonny_seed

logger = get_logger(__name__)

PAYLOAD_MAX_CHARS = 8000


def _ensure_small_json(value: Any, *, what: str) -> None:
    try:
        text = json.dumps(value, ensure_ascii=False, default=str)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{what} no es serializable a JSON") from exc
    if len(text) > PAYLOAD_MAX_CHARS:
        raise ValueError(f"{what} supera el tamaño máximo ({PAYLOAD_MAX_CHARS} caracteres)")


def get_run(db: Session, run_id: str) -> AgentRun | None:
    return (
        db.query(AgentRun)
        .options(joinedload(AgentRun.agent))
        .filter(AgentRun.id == run_id)
        .first()
    )


def list_runs_for_agent(db: Session, agent: Agent, limit: int = 50) -> list[AgentRun]:
    return (
        db.query(AgentRun)
        .filter(AgentRun.agent_id == agent.id)
        .order_by(AgentRun.created_at.desc())
        .limit(limit)
        .all()
    )


def create_run(
    db: Session,
    agent: Agent,
    user: User,
    *,
    initial_inputs: dict[str, Any] | None = None,
    message: str | None = None,
    dry_run: bool = False,
    initial_files: list[dict[str, Any]] | None = None,
) -> AgentRun:
    """initial_files: [{key, filename, content_type, content: bytes}] — adjuntos del
    lanzamiento; su referencia entra al contexto bajo la clave indicada."""
    if not agent_is_executable(agent):
        raise RunStateError("Este agente no tiene el modo de ejecución activado (checkpoint_config)")
    # B2 · Fail-closed: si una precondición nombra una tool que el agente no
    # tiene (typo, renombrado, cambio de grants), la parada declarada no
    # protegería nada. Mejor no arrancar que arrancar sin la barrera.
    orphan_tools = unknown_precondition_tools(agent)
    if orphan_tools:
        raise RunStateError(
            "Las precondiciones del agente nombran tools que no tiene concedidas: "
            f"{', '.join(orphan_tools)}. Corrige la configuración de ejecución o los grants "
            "antes de lanzar el ciclo."
        )
    if initial_inputs:
        _ensure_small_json(initial_inputs, what="Los datos iniciales")
        initial_inputs = sanitize_untrusted_json(initial_inputs)
    if message:
        message = sanitize_untrusted_text(message, max_chars=2000)

    run = AgentRun(
        agent_id=agent.id,
        correlation_id=new_correlation_id(),
        status="running",
        context=dict(initial_inputs or {}),
        max_turns=run_max_turns(agent),
        dry_run=dry_run,
        created_by=user.id,
    )
    db.add(run)
    db.flush()

    # CWP10 G8: lectura forzada de instrucciones — el agente acusa la release
    # activa en cada run; un cambio de release (nuevo hash) genera un ack nuevo.
    try:
        from app.services.governance_service import ensure_ack
        ensure_ack(db, str(agent.id), "agent", str(agent.id))
    except Exception:  # noqa: BLE001 — el ack nunca tumba el arranque del run
        pass

    if initial_files:
        from app.services.run_file_service import file_ref, save_run_file

        context = dict(run.context or {})
        for f in initial_files:
            rf = save_run_file(
                db, run,
                filename=f["filename"],
                content=f["content"],
                content_type=f.get("content_type"),
                kind="aportacion",
                origin="persona",
                uploaded_by=user.id,
                context_key=f["key"],
            )
            context[f["key"]] = file_ref(rf)
        run.context = context

    add_step(
        db, run, "status", "ciclo lanzado" + (" (modo prueba)" if dry_run else ""),
        detail={
            "initial_keys": sorted((run.context or {}).keys()),
            "files": [f["key"] for f in (initial_files or [])],
            "dry_run": dry_run,
        },
    )
    audit_run(
        db, run,
        actor_type="user", actor_label=_user_short_label(user),
        action="lanzó ciclo" + (" en modo prueba" if dry_run else ""),
        detail=(message or "—")[:200],
        user_id=user.id,
    )
    init_run_trace(db, run, agent, user)
    db.commit()
    return advance_run(db, run, {"type": "start", "message": message})


def _pending_input_requests(waiting: dict[str, Any] | None, values: dict[str, Any]) -> list[dict[str, Any]]:
    requests = list((waiting or {}).get("requests") or [])
    return [r for r in requests if isinstance(r, dict) and r.get("key") not in values]


def provide_inputs(
    db: Session, run: AgentRun, user: User, values: dict[str, Any], *, advance: bool = True
) -> AgentRun:
    if run.status != RUN_STATUS_WAITING_INPUT:
        raise RunStateError("El run no está esperando datos")
    if not values:
        raise ValueError("No se ha aportado ningún dato")
    _ensure_small_json(values, what="El dato aportado")

    waiting = run.waiting_on or {}
    requests = list(waiting.get("requests") or [])
    expected = {r.get("key") for r in requests}
    unknown = set(values.keys()) - expected
    if unknown:
        raise ValueError(f"Claves no solicitadas: {', '.join(sorted(unknown))}")

    # Lo aportado por personas son datos, no instrucciones: se sanea antes de
    # entrar al contexto (las claves ya están validadas contra lo solicitado).
    values = {k: sanitize_untrusted_json(v) for k, v in values.items()}

    # Reasignar (no mutar) para que SQLAlchemy detecte el cambio del JSON.
    run.context = {**(run.context or {}), **values}
    flag_modified(run, "context")
    add_step(
        db, run, "input", f"datos aportados: {', '.join(sorted(values.keys()))}",
        detail={"keys": sorted(values.keys()), "by": _user_short_label(user)},
    )
    record_human_event(
        run, "input",
        keys=sorted(values.keys()),
        values=values,
        by=_user_short_label(user),
    )
    audit_run(
        db, run,
        actor_type="user", actor_label=_user_short_label(user),
        action="aportó datos al ciclo",
        detail=", ".join(sorted(values.keys())),
        user_id=user.id,
    )

    from app.models.inbox_item import InboxItem

    items = (
        db.query(InboxItem)
        .filter(InboxItem.run_id == run.id, InboxItem.resolved == False, InboxItem.item_type == "input")  # noqa: E712
        .all()
    )
    for item in items:
        key = (item.scope or {}).get("key")
        if key in values:
            item.resolved = True
            item.process_status = "complete"
            item.icon = "✓"

    remaining = _pending_input_requests(waiting, values)
    if remaining:
        run.waiting_on = {**waiting, "requests": remaining}
        flag_modified(run, "waiting_on")
        run.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(run)
        return run

    run.waiting_on = None
    run.updated_at = datetime.utcnow()
    db.commit()
    if not advance:
        return run
    return advance_run(db, run, {"type": "input", "keys": sorted(values.keys())})


def iter_provide_inputs(
    db: Session, run: AgentRun, user: User, values: dict[str, Any]
) -> Iterator[tuple[str, Any]]:
    label = _user_short_label(user)
    keys = sorted(values.keys())
    run = provide_inputs(db, run, user, values, advance=False)
    yield (
        "human_event",
        {
            "kind": "input",
            "title": f"{label} aportó {', '.join(keys)}" if keys else f"{label} aportó datos",
        },
    )
    # El status sigue en waiting_input hasta que avance el motor. Si ya no
    # quedan peticiones, hay que reanudar: si no, el stream se corta y el
    # ciclo se queda colgado con el formulario otra vez.
    if _pending_input_requests(run.waiting_on if isinstance(run.waiting_on, dict) else None, values):
        yield ("result", run)
        return
    yield from iter_advance_run(db, run, {"type": "input", "keys": keys})


def get_approval(db: Session, run: AgentRun, approval_id: str) -> AgentRunApproval | None:
    return (
        db.query(AgentRunApproval)
        .filter(AgentRunApproval.id == approval_id, AgentRunApproval.run_id == run.id)
        .first()
    )


def resolve_approval(
    db: Session,
    run: AgentRun,
    approval: AgentRunApproval,
    user: User,
    *,
    verdict: str,
    payload: Any = None,
    comment: str | None = None,
    advance: bool = True,
) -> AgentRun:
    if approval.status != "pending":
        raise RunStateError("Esta aprobación ya está resuelta")
    if run.status != RUN_STATUS_WAITING_APPROVAL or (run.waiting_on or {}).get("approval_id") != approval.id:
        raise RunStateError("El run no está esperando esta aprobación")
    if verdict not in ("ok", "no_ok"):
        raise ValueError("verdict debe ser ok o no_ok")
    if payload is not None:
        _ensure_small_json(payload, what="El payload de la aprobación")
        # El payload entra al contexto y de ahí al prompt: se sanea (riesgo 5 del PLAN).
        payload = sanitize_untrusted_json(payload)
    if comment:
        comment = sanitize_untrusted_text(comment, max_chars=1000)

    now = datetime.utcnow()
    approval.verdict = verdict
    approval.payload = payload
    approval.decided_by = user.id
    approval.decided_at = now
    approval.status = "approved" if verdict == "ok" else "rejected"

    from app.models.inbox_item import InboxItem

    items = (
        db.query(InboxItem)
        .filter(InboxItem.run_id == run.id, InboxItem.resolved == False, InboxItem.item_type == "approval")  # noqa: E712
        .all()
    )
    for item in items:
        if (item.scope or {}).get("approval_id") == approval.id:
            item.resolved = True
            item.process_status = "complete"
            item.icon = "✓" if verdict == "ok" else "✕"

    decider = _user_short_label(user)
    audit_run(
        db, run,
        actor_type="user", actor_label=decider,
        action="aprobó parada" if verdict == "ok" else "rechazó parada",
        detail=f"{approval.key} · {approval.title}"
        + (f" · payload: {json.dumps(payload, ensure_ascii=False, default=str)[:200]}" if payload is not None else ""),
        result="OK" if verdict == "ok" else "Aviso",
        user_id=user.id,
    )

    record_human_event(
        run, "approval",
        key=approval.key,
        verdict=verdict,
        payload=payload,
        comment=comment,
        by=decider,
    )

    if verdict == "no_ok":
        run.status = RUN_STATUS_ESCALATED
        run.waiting_on = {
            "type": "escalated",
            "reason": f"aprobación «{approval.key}» rechazada por {decider}",
            "approval_id": approval.id,
        }
        run.updated_at = datetime.utcnow()
        add_step(
            db, run, "approval", f"aprobación rechazada: {approval.key}",
            detail={"verdict": verdict, "by": decider, "comment": comment},
        )
        from app.services.agent_run_engine import create_escalation_inbox_item

        create_escalation_inbox_item(db, run, run.agent, run.waiting_on["reason"])
        db.commit()
        db.refresh(run)
        return run

    datos = payload
    if datos is None:
        waiting = run.waiting_on if isinstance(run.waiting_on, dict) else {}
        if "propuesta" in waiting:
            datos = sanitize_untrusted_json(waiting.get("propuesta"))
    run.context = {
        **(run.context or {}),
        approval.key: {
            "aprobado": True,
            "datos": datos,
            "decidido_por": decider,
            "comentario": comment,
            "decidido_en": now.isoformat(),
        },
    }
    add_step(
        db, run, "approval", f"aprobación OK: {approval.key}",
        detail={"verdict": verdict, "by": decider, "has_payload": payload is not None},
    )
    db.commit()
    if not advance:
        return run
    return advance_run(db, run, {"type": "approval", "key": approval.key})


def iter_resolve_approval(
    db: Session,
    run: AgentRun,
    approval: AgentRunApproval,
    user: User,
    *,
    verdict: str,
    payload: Any = None,
    comment: str | None = None,
) -> Iterator[tuple[str, Any]]:
    label = _user_short_label(user)
    run = resolve_approval(
        db, run, approval, user,
        verdict=verdict, payload=payload, comment=comment, advance=False,
    )
    yield (
        "human_event",
        {
            "kind": "approval",
            "title": f"{label} aprobó" if verdict == "ok" else f"{label} rechazó",
            "body": comment,
            "verdict": verdict,
        },
    )
    if verdict == "no_ok":
        yield ("result", run)
        return
    yield from iter_advance_run(db, run, {"type": "approval", "key": approval.key})


def retry_run(db: Session, run: AgentRun, user: User, *, advance: bool = True) -> AgentRun:
    if run.status not in (RUN_STATUS_FAILED, RUN_STATUS_ESCALATED):
        raise RunStateError("Solo se puede reintentar un run fallido o escalado")
    from app.services.llm.agent_limits import run_max_rounds_per_advance

    # Un reintento explícito concede una ventana más de turnos; si no, un run
    # escalado por presupuesto volvería a escalar sin llegar a llamar al LLM.
    run.max_turns = max(run.max_turns, run.turns_used + run_max_rounds_per_advance(run.agent))
    resolve_run_inbox_items(db, run, only_types=("escalation",))
    audit_run(
        db, run,
        actor_type="user", actor_label=_user_short_label(user),
        action="reintentó ciclo",
        user_id=user.id,
    )
    db.commit()
    if not advance:
        return run
    return advance_run(db, run, {"type": "retry"})


def iter_retry_run(db: Session, run: AgentRun, user: User) -> Iterator[tuple[str, Any]]:
    run = retry_run(db, run, user, advance=False)
    yield ("status", {"message": "Reintentando el ciclo…"})
    yield from iter_advance_run(db, run, {"type": "retry"})


def resume_run(db: Session, run: AgentRun, user: User, *, advance: bool = True) -> AgentRun:
    """Reanudación manual: de una espera programada o de una detención."""
    if run.status not in (RUN_STATUS_SLEEPING, RUN_STATUS_PAUSED):
        raise RunStateError("El run no está en espera programada ni detenido")
    paused = run.status == RUN_STATUS_PAUSED
    audit_run(
        db, run,
        actor_type="user", actor_label=_user_short_label(user),
        action="reanudó ciclo detenido" if paused else "reanudó espera del ciclo",
        user_id=user.id,
    )
    db.commit()
    event = {"type": "resume_paused" if paused else "wake"}
    if not advance:
        return run
    return advance_run(db, run, event)


def iter_resume_run(db: Session, run: AgentRun, user: User) -> Iterator[tuple[str, Any]]:
    paused = run.status == RUN_STATUS_PAUSED
    run = resume_run(db, run, user, advance=False)
    yield ("status", {"message": "Reanudando el ciclo…"})
    yield from iter_advance_run(db, run, {"type": "resume_paused" if paused else "wake"})


# Estados en los que una persona puede escribir al ciclo. «running» queda fuera:
# hay que detenerlo primero (POST /pause). Los finales no admiten conversación.
MESSAGEABLE_STATUSES = (
    RUN_STATUS_WAITING_INPUT,
    RUN_STATUS_WAITING_APPROVAL,
    RUN_STATUS_SLEEPING,
    RUN_STATUS_PAUSED,
    RUN_STATUS_PENDING_CLOSE,
    RUN_STATUS_ESCALATED,
)


def pause_run(db: Session, run: AgentRun, user: User) -> AgentRun:
    """Pide detener un run en marcha. El bucle de avance aplica la parada entre
    rondas; si ninguna réplica está avanzando (estado running huérfano tras un
    despliegue), la parada se aplica aquí mismo."""
    if run.status != RUN_STATUS_RUNNING:
        raise RunStateError("El ciclo no está trabajando ahora mismo: ya puedes escribirle directamente")
    run.stop_requested = True
    run.updated_at = datetime.utcnow()
    audit_run(
        db, run,
        actor_type="user", actor_label=_user_short_label(user),
        action="pidió detener el ciclo",
        result="Aviso",
        user_id=user.id,
    )
    db.commit()

    owner = acquire_lease(db, run.id)
    if owner:
        # Nadie tiene el lease: no hay avance en curso que pueda ver la bandera.
        try:
            db.refresh(run)
            if run.status == RUN_STATUS_RUNNING and run.stop_requested:
                run.stop_requested = False
                run.status = RUN_STATUS_PAUSED
                run.waiting_on = {"type": "paused"}
                run.updated_at = datetime.utcnow()
                add_step(db, run, "status", f"detenido por {_user_short_label(user)}")
                db.commit()
        finally:
            release_lease(db, run.id, owner)
    db.refresh(run)
    return run


def send_user_message(
    db: Session,
    run: AgentRun,
    user: User,
    *,
    text: str | None,
    files: list[dict[str, Any]] | None = None,
    advance: bool = True,
) -> AgentRun:
    """Mensaje de una persona a un ciclo suspendido (texto y/o ficheros).

    files: [{filename, content_type, content: bytes}] — se registran como
    aportaciones y su referencia viaja en el evento (no entra al contexto:
    el agente decide qué hacer con ellas).
    """
    if run.status == RUN_STATUS_RUNNING:
        raise RunStateError("El agente está trabajando: detén el ciclo para poder escribirle")
    if run.status not in MESSAGEABLE_STATUSES:
        raise RunStateError("Este ciclo ya está cerrado y no admite mensajes")
    text = sanitize_untrusted_text(text, max_chars=2000) if text and text.strip() else None
    files = files or []
    if not text and not files:
        raise ValueError("Escribe un mensaje o adjunta un fichero")

    label = _user_short_label(user)
    event: dict[str, Any] = {"type": "user_message", "text": text}
    waiting = run.waiting_on or {}

    # Peticiones de datos aún sin responder: se le recuerdan al agente.
    if run.status == RUN_STATUS_WAITING_INPUT:
        event["pending"] = [r.get("key") for r in (waiting.get("requests") or [])]

    # Aprobación pendiente: la intervención la CANCELA (nada queda aprobado en
    # falso); si sigue haciendo falta, el agente la vuelve a pedir.
    if run.status == RUN_STATUS_WAITING_APPROVAL:
        approval_id = waiting.get("approval_id")
        for approval in run.approvals:
            if approval.id == approval_id and approval.status == "pending":
                approval.status = "cancelled"
                event["approval_cancelled"] = approval.key

    # Cierre propuesto: escribir equivale a cancelarlo — el trabajo continúa.
    if run.status == RUN_STATUS_PENDING_CLOSE:
        event["cierre_cancelado"] = True
        audit_run(
            db, run,
            actor_type="user", actor_label=label,
            action="canceló el cierre del ciclo",
            detail=(text or "con adjuntos")[:200],
            result="Aviso",
            user_id=user.id,
        )

    refs: list[dict[str, Any]] = []
    if files:
        from app.services.run_file_service import file_ref, save_run_file

        for f in files:
            rf = save_run_file(
                db, run,
                filename=f["filename"],
                content=f["content"],
                content_type=f.get("content_type"),
                kind="aportacion",
                origin="persona",
                uploaded_by=user.id,
            )
            refs.append(file_ref(rf))
        event["files"] = refs

    # Las paradas anteriores dejan de ser accionables: el mensaje las supera.
    resolve_run_inbox_items(db, run, only_types=("input", "approval", "close", "escalation"))
    add_step(
        db, run, "user_message",
        f"mensaje de {label}" + (f": {text[:200]}" if text else f" ({len(refs)} adjunto/s)"),
        detail={"text": text, "files": [r.get("file_id") for r in refs], "by": label},
    )
    record_human_event(
        run, "user_message",
        text=text,
        files=refs,
        by=label,
        cierre_cancelado=bool(event.get("cierre_cancelado")),
        approval_cancelled=event.get("approval_cancelled"),
    )
    audit_run(
        db, run,
        actor_type="user", actor_label=label,
        action="escribió al ciclo",
        detail=(text or f"{len(refs)} adjunto(s)")[:200],
        user_id=user.id,
    )
    db.commit()
    if not advance:
        run._advance_event = event  # type: ignore[attr-defined]
        return run
    return advance_run(db, run, event)


def iter_send_user_message(
    db: Session,
    run: AgentRun,
    user: User,
    *,
    text: str | None,
    files: list[dict[str, Any]] | None = None,
) -> Iterator[tuple[str, Any]]:
    label = _user_short_label(user)
    trimmed = (text or "").strip()
    run = send_user_message(db, run, user, text=text, files=files, advance=False)
    event = getattr(run, "_advance_event", None) or {"type": "user_message", "text": trimmed or None}
    yield (
        "human_event",
        {
            "kind": "message",
            "title": trimmed or f"{label} escribió al ciclo",
            "body": trimmed or None,
        },
    )
    yield from iter_advance_run(db, run, event)


def confirm_close(db: Session, run: AgentRun, user: User) -> AgentRun:
    """La persona confirma el cierre propuesto por el agente."""
    if run.status != RUN_STATUS_PENDING_CLOSE:
        raise RunStateError("Este ciclo no tiene un cierre propuesto pendiente")
    close_run(
        db, run,
        actor_label=_user_short_label(user),
        reason=f"cierre confirmado por {_user_short_label(user)}",
        user_id=user.id,
    )
    db.commit()
    db.refresh(run)
    return run


def abort_run(db: Session, run: AgentRun, user: User) -> AgentRun:
    if run.status not in RUN_ACTIVE_STATUSES and run.status not in (RUN_STATUS_FAILED, RUN_STATUS_ESCALATED):
        raise RunStateError("El run ya está en estado final")
    run.status = RUN_STATUS_ABORTED
    run.waiting_on = None
    run.wake_at = None
    run.stop_requested = False
    run.finished_at = datetime.utcnow()
    run.updated_at = datetime.utcnow()
    for approval in run.approvals:
        if approval.status == "pending":
            approval.status = "cancelled"
    resolve_run_inbox_items(db, run)
    add_step(db, run, "status", f"ciclo abortado por {_user_short_label(user)}")
    audit_run(
        db, run,
        actor_type="user", actor_label=_user_short_label(user),
        action="abortó ciclo",
        result="Aviso",
        user_id=user.id,
    )
    record_human_event(run, "abort", by=_user_short_label(user))
    record_advance_end(run)
    db.commit()
    db.refresh(run)
    return run


def wake_due_runs(db: Session, *, limit: int = 10) -> int:
    """Barrido del ticker (y de POST /api/runs/tick): esperas vencidas que se
    reanudan y cierres propuestos cuyo plazo de revisión venció sin respuesta."""
    now = datetime.utcnow()
    due = (
        db.query(AgentRun)
        .filter(AgentRun.status == RUN_STATUS_SLEEPING, AgentRun.wake_at <= now)
        .order_by(AgentRun.wake_at)
        .limit(limit)
        .all()
    )
    woken = 0
    for run in due:
        try:
            advance_run(db, run, {"type": "wake"})
            woken += 1
        except RunBusyError:
            continue
        except Exception as exc:
            logger.error(
                "Fallo al despertar run",
                extra_data={"run_id": run.id},
                exc_info=exc,
            )

    due_close = (
        db.query(AgentRun)
        .filter(AgentRun.status == RUN_STATUS_PENDING_CLOSE, AgentRun.wake_at <= now)
        .order_by(AgentRun.wake_at)
        .limit(limit)
        .all()
    )
    for run in due_close:
        try:
            close_run(
                db, run,
                actor_label="Motor de ciclos",
                reason="plazo de revisión vencido sin respuesta de las personas",
            )
            db.commit()
            woken += 1
        except Exception as exc:
            db.rollback()
            logger.error(
                "Fallo al auto-cerrar run",
                extra_data={"run_id": run.id},
                exc_info=exc,
            )
    return woken


# ---------------------------------------------------------------------------
# Serialización para la API
# ---------------------------------------------------------------------------

def run_out(run: AgentRun) -> dict[str, Any]:
    agent = run.agent
    return {
        "id": run.id,
        "agent_slug": agent.slug if agent else None,
        "agent_name": agent.name if agent else None,
        "agent_icon": agent.icon if agent else None,
        "agent_sonny": sonny_seed(agent),
        "correlation_id": run.correlation_id,
        "status": run.status,
        "waiting_on": run.waiting_on,
        "wake_at": run.wake_at,
        "turns_used": run.turns_used,
        "max_turns": run.max_turns,
        "dry_run": bool(run.dry_run),
        "summary": run.summary,
        "result": run.result,
        "last_error": run.last_error,
        "created_at": run.created_at,
        "updated_at": run.updated_at,
        "finished_at": run.finished_at,
    }


def run_detail_out(db: Session, run: AgentRun) -> dict[str, Any]:
    steps = (
        db.query(AgentRunStep)
        .filter(AgentRunStep.run_id == run.id)
        .order_by(AgentRunStep.seq)
        .all()
    )
    approvals = (
        db.query(AgentRunApproval)
        .filter(AgentRunApproval.run_id == run.id)
        .order_by(AgentRunApproval.created_at)
        .all()
    )
    return {
        **run_out(run),
        "context": run.context or {},
        "steps": [
            {
                "seq": s.seq,
                "kind": s.kind,
                "title": s.title,
                "detail": s.detail,
                "created_at": s.created_at,
            }
            for s in steps
        ],
        "approvals": [
            {
                "id": a.id,
                "key": a.key,
                "title": a.title,
                "context_html": a.context_html,
                "requested_to": a.requested_to,
                "status": a.status,
                "verdict": a.verdict,
                "payload": a.payload,
                "attachments": a.attachments,
                "decided_at": a.decided_at,
                "created_at": a.created_at,
            }
            for a in approvals
        ],
        "files": [run_file_out(rf) for rf in list_run_files(db, run)],
    }
