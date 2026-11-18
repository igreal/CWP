"""Orquestación entre agentes y personas: expedientes, delegación, revisión y despacho.

Reglas (guardarraíles):
- Todo traspaso de trabajo es un **paso** dentro de un **expediente**; nadie delega fuera de él.
- Profundidad máxima de delegación ``MAX_DEPTH`` y como mucho ``MAX_STEPS`` pasos por expediente.
- Un agente no puede delegar en sí mismo ni en quien ya está por encima en la cadena (bucles).
- Presupuesto de tokens por expediente: al agotarse, el trabajo se detiene y se avisa al responsable.
- Humano en sombra: el resultado de un agente queda **en revisión** hasta que la persona
  responsable del agente lo aprueba, lo corrige o lo devuelve (salvo agentes marcados como
  autónomos en su ficha: ``trigger_config.orquestacion.revision = "nunca"``).
- Un paso de agente que falla dos veces o se queda colgado se escala al responsable del expediente.
"""
from __future__ import annotations

import contextvars
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from typing import Any, Optional

from sqlalchemy import func, or_, update
from sqlalchemy.orm import Session

from app.core.logger import get_logger
from app.models.agent import Agent
from app.models.case import (
    CASE_ACTIVE,
    CASE_CANCELLED,
    CASE_CLOSED,
    CASE_DONE,
    CASE_OPEN,
    CASE_WAITING,
    STEP_CANCELLED,
    STEP_DONE,
    STEP_PENDING,
    STEP_REJECTED,
    STEP_REVIEW,
    STEP_RUNNING,
    STEP_TERMINAL,
    STEP_WAITING,
    Case,
    CaseEvent,
    CaseStep,
)
from app.models.user import User

logger = get_logger(__name__)

MAX_DEPTH = 3
MAX_STEPS = 25
MAX_ATTEMPTS = 2
STALE_AFTER = timedelta(minutes=30)
DEFAULT_TOKEN_BUDGET = 400_000

_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="cwp-expedientes")
_inflight: set[str] = set()
_inflight_lock = threading.Lock()


class CaseError(ValueError):
    pass


# ─────────────────────────── destinos (directorio de puestos) ───────────────────────────


def _agent_code(agent: Agent) -> str:
    m = re.match(r"^([A-Z]{1,5}-\d{1,3})\b", agent.name or "")
    return m.group(1) if m else agent.slug


def directory(db: Session) -> list[dict[str, Any]]:
    """Puestos a los que se puede encargar trabajo: agentes activos y puestos humanos."""
    from app.models.org import OrgPerson, OrgPosition

    out: list[dict[str, Any]] = []
    for a in db.query(Agent).filter(Agent.enabled.is_(True)).order_by(Agent.name).all():
        out.append({"tipo": "agente", "ref": a.slug, "codigo": _agent_code(a), "nombre": a.name,
                    "descripcion": (a.mission or "")[:160]})
    people = db.query(OrgPerson).filter(OrgPerson.is_active.is_(True)).all()
    by_pos: dict[str, list[OrgPerson]] = {}
    for p in people:
        if p.position_id:
            by_pos.setdefault(str(p.position_id), []).append(p)
    for pos in db.query(OrgPosition).order_by(OrgPosition.code).all():
        ppl = by_pos.get(str(pos.id), [])
        out.append({"tipo": "puesto", "ref": pos.code, "codigo": pos.code, "nombre": pos.title,
                    "personas": [p.full_name for p in ppl],
                    "con_usuario": any(p.user_id for p in ppl)})
    return out


def resolve_destination(db: Session, text: str) -> tuple[str, Any, str]:
    """«DW-03», «dw-03-incidencias», «HUM-05», «Técnico de mantenimiento» → (tipo, objeto, etiqueta)."""
    from app.models.org import OrgPosition

    raw = (text or "").strip()
    if not raw:
        raise CaseError("Indica a qué puesto o agente va el encargo")
    low = raw.lower()
    agents = db.query(Agent).filter(Agent.enabled.is_(True)).all()
    positions = db.query(OrgPosition).all()
    for a in agents:
        if low in (a.slug.lower(), _agent_code(a).lower(), (a.name or "").lower()):
            return "agente", a, a.name
    for p in positions:
        if low in ((p.code or "").lower(), (p.title or "").lower()):
            return "puesto", p, f"{p.code} {p.title}"
    code = low.split()[0]
    for a in agents:
        if _agent_code(a).lower() == code:
            return "agente", a, a.name
    for p in positions:
        if (p.code or "").lower() == code:
            return "puesto", p, f"{p.code} {p.title}"
    hits = [("agente", a, a.name) for a in agents if low in (a.name or "").lower()]
    hits += [("puesto", p, f"{p.code} {p.title}") for p in positions if low in (p.title or "").lower()]
    if len(hits) == 1:
        return hits[0]
    names = ", ".join(sorted({f"{_agent_code(a)}" for a in agents} | {p.code for p in positions}))
    if hits:
        raise CaseError(f"«{raw}» es ambiguo; usa el código exacto. Disponibles: {names}")
    raise CaseError(f"No conozco el destino «{raw}». Disponibles: {names}")


def _position_users(db: Session, position_id: str) -> list[str]:
    from app.models.org import OrgPerson

    rows = (
        db.query(OrgPerson.user_id)
        .filter(OrgPerson.position_id == position_id, OrgPerson.is_active.is_(True), OrgPerson.user_id.isnot(None))
        .all()
    )
    return [str(r[0]) for r in rows]


def _agent_review_mode(agent: Agent) -> str:
    tc = agent.trigger_config if isinstance(agent.trigger_config, dict) else {}
    orq = tc.get("orquestacion") if isinstance(tc.get("orquestacion"), dict) else {}
    return str(orq.get("revision") or "siempre")


def _agent_reviewer(db: Session, agent: Agent, case: Case) -> Optional[str]:
    if agent.owner_user_id:
        u = db.get(User, agent.owner_user_id)
        if u is not None and u.is_active:
            return str(u.id)
    return str(case.owner_user_id) if case.owner_user_id else None


# ─────────────────────────── eventos y estado ───────────────────────────


def add_event(db: Session, case: Case, kind: str, text: str | None = None, *, step: CaseStep | None = None,
              actor_kind: str = "sistema", actor_label: str = "CWP", data: dict | None = None) -> CaseEvent:
    ev = CaseEvent(case_id=case.id, step_id=step.id if step else None, kind=kind, actor_kind=actor_kind,
                   actor_label=(actor_label or "CWP")[:200], text=(text or None), data=data)
    db.add(ev)
    _notice_for_event(db, case, kind, text, step, data)
    return ev


def _notice_for_event(db: Session, case: Case, kind: str, text: str | None, step: CaseStep | None,
                      data: dict | None) -> None:
    """CWP 3.2: los hechos del expediente que necesitan a una persona llegan a su bandeja."""
    from app.services import notices as N

    link = {"tipo": "expediente", "id": str(case.id)}
    agent = db.get(Agent, step.assignee_agent_id) if step is not None and step.assignee_agent_id else None
    if kind == "escalado":
        N.safe_notify(db, kind="problema", title=f"{case.code} · necesita a una persona", body=text, agent=agent,
                      user_ids=[case.owner_user_id], source="sistema", link=link, correlation_id=case.code,
                      dedupe_key=f"case:{case.id}:escalado:{step.id if step else ''}")
    elif kind == "resultado" and step is not None and (data or {}).get("revision"):
        N.safe_notify(db, kind="accion", title=f"{case.code} · revisa el trabajo de {step.assignee_label}",
                      body=(text or "")[:1500], agent=agent, user_ids=[step.reviewer_user_id or case.owner_user_id],
                      source="sistema", link=link, correlation_id=case.code, dedupe_key=f"case-step:{step.id}:revision")
    elif kind == "cerrado" and case.status == CASE_DONE and case.created_by_agent_id is None:
        N.safe_notify(db, kind="terminado", title=f"{case.code} resuelto · {case.title}"[:300],
                      body=(case.result or text or "")[:3000], user_ids=[case.owner_user_id], source="sistema",
                      link=link, correlation_id=case.code, dedupe_key=f"case:{case.id}:cerrado")
    elif kind in ("revisado", "devuelto") and step is not None:
        N.resolve_by_link(db, "expediente", str(case.id), kinds=("accion",))


def _steps(db: Session, case: Case) -> list[CaseStep]:
    return db.query(CaseStep).filter(CaseStep.case_id == case.id).order_by(CaseStep.created_at).all()


def refresh_case_status(db: Session, case: Case) -> str:
    if case.status in CASE_CLOSED:
        return case.status
    steps = _steps(db, case)
    human = [s for s in steps if s.status == STEP_PENDING and not s.assignee_agent_id]
    if any(s.status == STEP_REVIEW for s in steps) or human:
        case.status = CASE_WAITING
    elif any(s.status in (STEP_PENDING, STEP_RUNNING, STEP_WAITING) for s in steps):
        case.status = CASE_ACTIVE
    else:
        root = next((s for s in steps if s.parent_step_id is None), None)
        case.status = CASE_WAITING if root is not None and root.status == STEP_REJECTED else CASE_OPEN
    return case.status


def _actor(user: User | None = None, agent: Agent | None = None) -> tuple[str, str]:
    if agent is not None:
        return "agente", agent.name
    if user is not None:
        return "persona", (user.display_name or user.email or "Persona")
    return "sistema", "CWP"


# ─────────────────────────── creación y delegación ───────────────────────────


def _next_code(db: Session) -> str:
    year = datetime.utcnow().year
    prefix = f"EXP-{year}-"
    from app.core.tenancy import company_scope

    with company_scope():  # código único por empresa (uq_cases_tenant_code), no por departamento
        last = (
            db.query(func.max(Case.code)).filter(Case.code.like(f"{prefix}%")).scalar()
        )
    n = int(last.rsplit("-", 1)[-1]) + 1 if last else 1
    return f"{prefix}{n:04d}"


def create_case(
    db: Session,
    *,
    title: str,
    destination: str,
    request: str,
    expected: str | None = None,
    description: str | None = None,
    owner_user: User | None = None,
    created_by_user: User | None = None,
    created_by_agent: Agent | None = None,
    origin_kind: str = "persona",
    origin_ref: str | None = None,
    due_at: datetime | None = None,
    priority: str = "normal",
    token_budget: int | None = DEFAULT_TOKEN_BUDGET,
) -> Case:
    title = (title or "").strip()[:300]
    if not title:
        raise CaseError("El expediente necesita un título")
    if not (request or "").strip():
        raise CaseError("Describe qué hay que hacer")
    owner = owner_user or created_by_user
    case = Case(
        code=_next_code(db), title=title, description=(description or None), status=CASE_OPEN,
        priority=priority if priority in ("baja", "normal", "alta", "urgente") else "normal",
        origin_kind=origin_kind, origin_ref=(origin_ref or None),
        owner_user_id=owner.id if owner else None,
        created_by_user_id=created_by_user.id if created_by_user else None,
        created_by_agent_id=created_by_agent.id if created_by_agent else None,
        due_at=due_at, token_budget=token_budget,
    )
    db.add(case)
    db.flush()
    kind, label = _actor(created_by_user, created_by_agent)
    add_event(db, case, "creado", title, actor_kind=kind, actor_label=label,
              data={"origen": origin_kind, "ref": origin_ref})
    add_step(db, case, None, destination, request, expected, requested_by_user=created_by_user,
             requested_by_agent=created_by_agent, due_at=due_at)
    refresh_case_status(db, case)
    db.flush()
    return case


def _ancestor_agent_ids(db: Session, step: CaseStep | None) -> set[str]:
    out: set[str] = set()
    cur = step
    while cur is not None:
        if cur.assignee_agent_id:
            out.add(str(cur.assignee_agent_id))
        cur = db.get(CaseStep, cur.parent_step_id) if cur.parent_step_id else None
    return out


def add_step(
    db: Session,
    case: Case,
    parent: CaseStep | None,
    destination: str,
    request: str,
    expected: str | None = None,
    *,
    requested_by_user: User | None = None,
    requested_by_agent: Agent | None = None,
    due_at: datetime | None = None,
) -> CaseStep:
    if case.status in CASE_CLOSED:
        raise CaseError("El expediente está cerrado")
    depth = (parent.depth + 1) if parent is not None else 0
    if depth > MAX_DEPTH:
        raise CaseError(f"Límite de delegación alcanzado ({MAX_DEPTH} niveles). Resuélvelo tú o devuelve el resultado.")
    if db.query(func.count(CaseStep.id)).filter(CaseStep.case_id == case.id).scalar() >= MAX_STEPS:
        raise CaseError(f"El expediente ya tiene {MAX_STEPS} pasos; hay que cerrarlo o escalarlo a una persona.")
    kind, target, label = resolve_destination(db, destination)
    step = CaseStep(
        case_id=case.id, parent_step_id=parent.id if parent is not None else None, depth=depth,
        request=request.strip()[:6000], expected=(expected or "").strip()[:2000] or None, due_at=due_at,
        status=STEP_PENDING, assignee_label=label[:200],
    )
    if kind == "agente":
        if requested_by_agent is not None and str(target.id) == str(requested_by_agent.id):
            raise CaseError("Un agente no puede delegar en sí mismo")
        if str(target.id) in _ancestor_agent_ids(db, parent):
            raise CaseError(f"{target.name} ya participa en esta cadena: delegarle crearía un bucle")
        step.assignee_agent_id = target.id
        step.review_required = _agent_review_mode(target) != "nunca"
        step.reviewer_user_id = _agent_reviewer(db, target, case) if step.review_required else None
    else:
        step.assignee_position_id = target.id
    rb_kind, rb_label = _actor(requested_by_user, requested_by_agent)
    step.requested_by_label = rb_label
    step.requested_by_user_id = requested_by_user.id if requested_by_user else None
    step.requested_by_agent_id = requested_by_agent.id if requested_by_agent else None
    db.add(step)
    db.flush()
    if parent is not None and parent.status in (STEP_RUNNING, STEP_PENDING):
        parent.status = STEP_WAITING
    add_event(db, case, "delegado" if parent is not None else "asignado",
              f"{label}: {request.strip()[:400]}", step=step, actor_kind=rb_kind, actor_label=rb_label,
              data={"destino": label, "entregable": expected})
    refresh_case_status(db, case)
    return step


# ─────────────────────────── resultados, revisión y cierre ───────────────────────────


def complete_step(db: Session, step: CaseStep, result: str, *, ok: bool = True,
                  user: User | None = None, agent: Agent | None = None) -> CaseStep:
    if step.status in STEP_TERMINAL:
        raise CaseError("Este paso ya está cerrado")
    case = db.get(Case, step.case_id)
    kind, label = _actor(user, agent)
    step.result = (result or "").strip()[:20000] or ("Sin resultado" if ok else "No se pudo completar")
    if agent is not None and step.review_required and ok:
        step.status = STEP_REVIEW
        add_event(db, case, "resultado", step.result[:1500], step=step, actor_kind=kind, actor_label=label,
                  data={"revision": True})
        refresh_case_status(db, case)
        return step
    _finish(db, case, step, STEP_DONE if ok else STEP_REJECTED, kind, label)
    return step


def _finish(db: Session, case: Case, step: CaseStep, status: str, actor_kind: str, actor_label: str) -> None:
    step.status = status
    step.finished_at = datetime.utcnow()
    add_event(db, case, "hecho" if status == STEP_DONE else "rechazado", (step.result or "")[:1500], step=step,
              actor_kind=actor_kind, actor_label=actor_label)
    _after_terminal(db, case, step)


def _after_terminal(db: Session, case: Case, step: CaseStep) -> None:
    if step.parent_step_id:
        parent = db.get(CaseStep, step.parent_step_id)
        siblings = db.query(CaseStep).filter(CaseStep.parent_step_id == parent.id).all()
        if parent.status == STEP_WAITING and all(s.status in STEP_TERMINAL for s in siblings):
            parent.status = STEP_PENDING
            add_event(db, case, "retoma", f"{parent.assignee_label} retoma el trabajo con los resultados",
                      step=parent)
    elif step.status == STEP_DONE:
        case.status = CASE_DONE
        case.result = step.result
        case.closed_at = datetime.utcnow()
        add_event(db, case, "cerrado", "Expediente resuelto")
    refresh_case_status(db, case)


def review_step(db: Session, step: CaseStep, user: User, decision: str, note: str | None = None,
                corrected: str | None = None) -> CaseStep:
    if step.status != STEP_REVIEW:
        raise CaseError("Este paso no está pendiente de revisión")
    case = db.get(Case, step.case_id)
    label = user.display_name or user.email
    step.reviewed_at = datetime.utcnow()
    step.review_note = (note or "").strip() or None
    step.review_decision = decision
    if decision == "aprobado":
        add_event(db, case, "revisado", f"Aprobado. {note or ''}".strip(), step=step, actor_kind="persona", actor_label=label)
        _finish(db, case, step, STEP_DONE, "persona", label)
    elif decision == "corregido":
        if not (corrected or "").strip():
            raise CaseError("Escribe el resultado corregido")
        step.result = corrected.strip()[:20000]
        add_event(db, case, "revisado", "Corregido por la persona responsable", step=step, actor_kind="persona", actor_label=label)
        _finish(db, case, step, STEP_DONE, "persona", label)
    elif decision == "devuelto":
        if not step.review_note:
            raise CaseError("Indica qué debe corregir el agente")
        step.status = STEP_PENDING
        add_event(db, case, "devuelto", step.review_note, step=step, actor_kind="persona", actor_label=label)
        refresh_case_status(db, case)
    elif decision == "rechazado":
        add_event(db, case, "revisado", f"Rechazado. {note or ''}".strip(), step=step, actor_kind="persona", actor_label=label)
        _finish(db, case, step, STEP_REJECTED, "persona", label)
    else:
        raise CaseError("Decisión no válida")
    return step


def close_case(db: Session, case: Case, user: User, *, result: str | None = None, cancel: bool = False) -> Case:
    if case.status in CASE_CLOSED:
        raise CaseError("El expediente ya está cerrado")
    for s in _steps(db, case):
        if s.status not in STEP_TERMINAL:
            s.status = STEP_CANCELLED
            s.finished_at = datetime.utcnow()
    case.status = CASE_CANCELLED if cancel else CASE_DONE
    case.result = (result or "").strip() or case.result
    case.closed_at = datetime.utcnow()
    add_event(db, case, "cancelado" if cancel else "cerrado", result, actor_kind="persona",
              actor_label=user.display_name or user.email)
    return case


def comment(db: Session, case: Case, user: User, text: str) -> CaseEvent:
    if not (text or "").strip():
        raise CaseError("Comentario vacío")
    return add_event(db, case, "comentario", text.strip()[:4000], actor_kind="persona",
                     actor_label=user.display_name or user.email)


# ─────────────────────────── visibilidad ───────────────────────────


def is_case_admin(db: Session, user: User) -> bool:
    from app.core.dependencies import _is_platform_admin

    return _is_platform_admin(db, user)


def my_position_ids(db: Session, user: User) -> list[str]:
    from app.models.org import OrgPerson

    rows = db.query(OrgPerson.position_id).filter(OrgPerson.user_id == user.id, OrgPerson.is_active.is_(True)).all()
    return [str(r[0]) for r in rows if r[0]]


def can_see(db: Session, case: Case, user: User) -> bool:
    if is_case_admin(db, user):
        return True
    uid = str(user.id)
    if uid in {str(case.owner_user_id), str(case.created_by_user_id)}:
        return True
    pos = set(my_position_ids(db, user))
    for s in _steps(db, case):
        if uid in {str(s.reviewer_user_id), str(s.assignee_user_id), str(s.requested_by_user_id)}:
            return True
        if s.assignee_position_id and str(s.assignee_position_id) in pos:
            return True
    return False


def list_cases(db: Session, user: User, scope: str = "abiertos") -> list[Case]:
    q = db.query(Case)
    if scope == "abiertos":
        q = q.filter(Case.status.notin_(CASE_CLOSED))
    elif scope == "cerrados":
        q = q.filter(Case.status.in_(CASE_CLOSED))
    cases = q.order_by(Case.updated_at.desc()).limit(300).all()
    if is_case_admin(db, user) and scope != "mios":
        return cases
    return [c for c in cases if can_see(db, c, user)]


def my_queue(db: Session, user: User) -> list[CaseStep]:
    """Lo que espera a esta persona: revisiones y encargos a su puesto o a ella."""
    pos = my_position_ids(db, user)
    conds = [CaseStep.reviewer_user_id == user.id, CaseStep.assignee_user_id == user.id]
    if pos:
        conds.append(CaseStep.assignee_position_id.in_(pos))
    steps = (
        db.query(CaseStep)
        .filter(or_(*conds))
        .filter(or_(CaseStep.status == STEP_REVIEW,
                    (CaseStep.status == STEP_PENDING) & CaseStep.assignee_agent_id.is_(None)))
        .order_by(CaseStep.created_at)
        .all()
    )
    return [s for s in steps if s.status == STEP_PENDING or str(s.reviewer_user_id) == str(user.id)]


# ─────────────────────────── despacho a agentes ───────────────────────────


def _responsible_user(db: Session, case: Case, agent: Agent) -> Optional[User]:
    for uid in (agent.owner_user_id, case.owner_user_id):
        if uid:
            u = db.get(User, uid)
            if u is not None and u.is_active:
                return u
    return None


def _children_summary(db: Session, step: CaseStep) -> str:
    kids = db.query(CaseStep).filter(CaseStep.parent_step_id == step.id).order_by(CaseStep.created_at).all()
    if not kids:
        return ""
    lines = []
    for k in kids:
        estado = {"hecho": "HECHO", "rechazado": "NO SE PUDO", "cancelado": "CANCELADO"}.get(k.status, k.status)
        lines.append(f"- {k.assignee_label} [{estado}] · encargo: {k.request[:300]}\n  Resultado: {(k.result or '—')[:3000]}")
    return "\n".join(lines)


def step_prompt(db: Session, case: Case, step: CaseStep) -> str:
    parts = [
        f"[Expediente {case.code} · {case.title}]",
        f"Encargo de {step.requested_by_label or 'el responsable'}: {step.request}",
    ]
    if step.expected:
        parts.append(f"Entregable esperado: {step.expected}")
    if case.description:
        parts.append(f"Contexto del expediente: {case.description[:3000]}")
    kids = _children_summary(db, step)
    if kids:
        parts.append("Resultados de los encargos que delegaste:\n" + kids)
    if step.review_note and step.review_decision == "devuelto":
        parts.append(f"La persona responsable te devolvió el trabajo con esta indicación: {step.review_note}")
    parts.append(
        "Hazlo con tus herramientas y procedimientos. Si parte del trabajo corresponde a otro puesto, usa "
        "`delegar_trabajo` y termina tu turno. Cuando tengas el entregable, llama a `entregar_resultado`."
    )
    return "\n\n".join(parts)


def _html_to_text(html: str) -> str:
    text = re.sub(r"<br\s*/?>|</p>|</li>|</h\d>", "\n", html or "", flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _update_tokens(db: Session, case: Case) -> None:
    from app.models.llm_usage import LlmUsageEvent

    sessions = [s.session_id for s in _steps(db, case) if s.session_id]
    if not sessions:
        return
    used = (
        db.query(func.coalesce(func.sum(LlmUsageEvent.total_tokens), 0))
        .filter(LlmUsageEvent.conversation_id.in_(sessions))
        .scalar()
    )
    case.tokens_used = int(used or 0)


def run_step(db: Session, step: CaseStep) -> None:
    """Ejecuta el turno del agente asignado (bloqueante)."""
    from app.models.conversation import ConversationMessage, ConversationSession
    from app.services.agent_chat_helpers import build_welcome_html
    from app.services.inbox_helpers import new_correlation_id
    from app.services.inbox_service import send_message

    case = db.get(Case, step.case_id)
    agent = db.get(Agent, step.assignee_agent_id)
    if agent is None or not agent.enabled:
        raise CaseError("El agente asignado no está disponible")
    user = _responsible_user(db, case, agent)
    if user is None:
        raise CaseError("Ni el agente ni el expediente tienen una persona responsable activa")
    session = db.get(ConversationSession, step.session_id) if step.session_id else None
    if session is None:
        session = ConversationSession(correlation_id=new_correlation_id(), user_id=user.id, agent_id=agent.id,
                                      status="new")
        db.add(session)
        db.flush()
        db.add(ConversationMessage(session_id=session.id, role="agent", content_html=build_welcome_html(agent)))
        step.session_id = session.id
    db.commit()
    db.refresh(session)
    _, agent_msg, _ = send_message(db, session, user, step_prompt(db, case, step))
    db.refresh(step)
    case = db.get(Case, step.case_id)
    if step.status == STEP_RUNNING:
        from app.models.audit_event import AuditEvent

        last = (
            db.query(AuditEvent)
            .filter(AuditEvent.session_id == session.id, AuditEvent.actor_type == "agent")
            .order_by(AuditEvent.created_at.desc())
            .first()
        )
        if last is not None and (last.result or "OK").upper() not in ("OK", "PENDIENTE", "PENDING"):
            _update_tokens(db, case)
            db.commit()
            raise CaseError(last.detail or "El agente no pudo trabajar (modelo de IA no disponible)")
        # El agente respondió sin entregar ni delegar: su respuesta es el resultado.
        text = _html_to_text(getattr(agent_msg, "content_html", "") or "")
        complete_step(db, step, text or "El agente no dejó resultado", agent=agent)
    _update_tokens(db, case)
    db.commit()


def _execute(tenant_id: str, step_id: str) -> None:
    from app.core.database import SessionLocal
    from app.core.tenancy import tenant_scope

    try:
        with tenant_scope(tenant_id):
            db = SessionLocal()
            try:
                step = db.get(CaseStep, step_id)
                if step is None:
                    return
                try:
                    run_step(db, step)
                except Exception as exc:  # noqa: BLE001
                    db.rollback()
                    step = db.get(CaseStep, step_id)
                    _fail(db, step, str(exc))
                    db.commit()
                    logger.warning("Paso de expediente con error", extra_data={"paso": step_id, "error": str(exc)})
            finally:
                db.close()
    finally:
        with _inflight_lock:
            _inflight.discard(step_id)


def _fail(db: Session, step: CaseStep, error: str) -> None:
    case = db.get(Case, step.case_id)
    step.error = error[:2000]
    if step.attempts >= MAX_ATTEMPTS:
        step.result = f"No se pudo completar tras {step.attempts} intentos: {error[:500]}"
        add_event(db, case, "escalado", f"{step.assignee_label} no pudo completar el encargo. Necesita a una persona.",
                  step=step, data={"error": error[:500]})
        _finish(db, case, step, STEP_REJECTED, "sistema", "CWP")
    else:
        step.status = STEP_PENDING
        add_event(db, case, "reintento", f"Error: {error[:300]}. Se reintentará.", step=step)
        refresh_case_status(db, case)


def _claim(db: Session, step_id: str) -> bool:
    res = db.execute(
        update(CaseStep)
        .where(CaseStep.id == step_id, CaseStep.status == STEP_PENDING)
        .values(status=STEP_RUNNING, started_at=datetime.utcnow(), attempts=CaseStep.attempts + 1,
                updated_at=datetime.utcnow())
        .execution_options(synchronize_session=False)
    )
    db.commit()
    return (res.rowcount or 0) == 1


def _submit(tenant_id: str, step_id: str) -> bool:
    with _inflight_lock:
        if step_id in _inflight:
            return False
        _inflight.add(step_id)
    from app.services.runtime_quota import run_in_slot

    _executor.submit(contextvars.copy_context().run, run_in_slot, tenant_id, _execute, tenant_id, step_id)
    return True


def dispatch_pending(db: Session, now: datetime | None = None) -> int:
    """Ticker (por empresa): lanza los pasos de agente pendientes y recupera los colgados."""
    from app.core.tenancy import require_tenant_id

    tid = require_tenant_id()
    now = now or datetime.utcnow()
    stale = (
        db.query(CaseStep)
        .filter(CaseStep.status == STEP_RUNNING, CaseStep.started_at < now - STALE_AFTER)
        .all()
    )
    for s in stale:
        with _inflight_lock:
            busy = str(s.id) in _inflight
        if not busy:
            _fail(db, s, "El agente no terminó en 30 minutos")
    if stale:
        db.commit()
    launched = 0
    pending = (
        db.query(CaseStep)
        .filter(CaseStep.status == STEP_PENDING, CaseStep.assignee_agent_id.isnot(None))
        .order_by(CaseStep.created_at)
        .limit(10)
        .all()
    )
    from app.services.runtime_quota import has_capacity

    for s in pending:
        if not has_capacity(tid):
            break
        case = db.get(Case, s.case_id)
        if case is None or case.status in CASE_CLOSED:
            continue
        if case.token_budget and case.tokens_used >= case.token_budget:
            s.status = STEP_RUNNING
            s.attempts = MAX_ATTEMPTS
            _fail(db, s, f"Presupuesto de IA del expediente agotado ({case.tokens_used:,} tokens)".replace(",", "."))
            db.commit()
            continue
        if _claim(db, str(s.id)) and _submit(tid, str(s.id)):
            launched += 1
    return launched


def kick(db: Session) -> None:
    """Tras crear o devolver un paso: intenta despacharlo ya, sin esperar al ticker."""
    try:
        db.commit()
        dispatch_pending(db)
    except Exception as exc:  # noqa: BLE001
        logger.warning("No se pudo despachar el expediente al momento", extra_data={"error": str(exc)})


# ─────────────────────────── salida para la API ───────────────────────────


def _iso(d: datetime | None) -> str | None:
    return d.isoformat() + "Z" if d else None


def step_out(s: CaseStep) -> dict[str, Any]:
    return {
        "id": str(s.id), "padre": str(s.parent_step_id) if s.parent_step_id else None, "nivel": s.depth,
        "tipo": "agente" if s.assignee_agent_id else "persona", "asignado": s.assignee_label,
        "encargo": s.request, "entregable": s.expected, "pedido_por": s.requested_by_label,
        "estado": s.status, "resultado": s.result, "error": s.error, "intentos": s.attempts,
        "consulta": str(s.session_id) if s.session_id else None,
        "revision": s.review_required, "revisor": str(s.reviewer_user_id) if s.reviewer_user_id else None,
        "decision": s.review_decision, "nota": s.review_note,
        "creado": _iso(s.created_at), "inicio": _iso(s.started_at), "fin": _iso(s.finished_at),
        "plazo": _iso(s.due_at), "expediente": str(s.case_id),
    }


def case_out(db: Session, c: Case, *, full: bool = False) -> dict[str, Any]:
    owner = db.get(User, c.owner_user_id) if c.owner_user_id else None
    steps = _steps(db, c)
    out = {
        "id": str(c.id), "codigo": c.code, "titulo": c.title, "descripcion": c.description, "estado": c.status,
        "prioridad": c.priority, "origen": c.origin_kind, "origen_ref": c.origin_ref,
        "responsable": (owner.display_name or owner.email) if owner else None,
        "responsable_id": str(c.owner_user_id) if c.owner_user_id else None,
        "tokens": c.tokens_used, "presupuesto": c.token_budget, "resultado": c.result,
        "creado": _iso(c.created_at), "actualizado": _iso(c.updated_at), "cerrado": _iso(c.closed_at),
        "plazo": _iso(c.due_at),
        "pasos_total": len(steps), "pasos_abiertos": sum(1 for s in steps if s.status not in STEP_TERMINAL),
        "en_revision": sum(1 for s in steps if s.status == STEP_REVIEW),
    }
    if full:
        out["pasos"] = [step_out(s) for s in steps]
        out["eventos"] = [
            {"id": str(e.id), "tipo": e.kind, "actor": e.actor_label, "actor_tipo": e.actor_kind, "texto": e.text,
             "paso": str(e.step_id) if e.step_id else None, "fecha": _iso(e.created_at)}
            for e in c.events
        ]
    return out


def review_metrics(db: Session, days: int = 90) -> list[dict[str, Any]]:
    """Humano en sombra: cómo se aceptan los resultados de cada agente (base para darle más autonomía)."""
    since = datetime.utcnow() - timedelta(days=days)
    rows = (
        db.query(CaseStep.assignee_agent_id, CaseStep.review_decision, func.count(CaseStep.id))
        .filter(CaseStep.assignee_agent_id.isnot(None), CaseStep.reviewed_at.isnot(None), CaseStep.reviewed_at >= since)
        .group_by(CaseStep.assignee_agent_id, CaseStep.review_decision)
        .all()
    )
    by: dict[str, dict[str, int]] = {}
    for aid, decision, n in rows:
        by.setdefault(str(aid), {})[decision or "—"] = int(n)
    out = []
    for aid, counts in by.items():
        agent = db.get(Agent, aid)
        total = sum(counts.values())
        ok = counts.get("aprobado", 0)
        out.append({
            "agente": agent.name if agent else aid, "slug": agent.slug if agent else None, "revisados": total,
            "aprobados": ok, "corregidos": counts.get("corregido", 0), "devueltos": counts.get("devuelto", 0),
            "rechazados": counts.get("rechazado", 0), "aceptacion": round(ok / total, 3) if total else None,
            "revision": _agent_review_mode(agent) if agent else None,
        })
    return sorted(out, key=lambda r: -(r["revisados"]))
