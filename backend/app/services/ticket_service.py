"""Tickets: lógica de negocio — proyectos, tickets, sprints, historial y automatismos.

- Códigos legibles ``CLAVE-N`` por proyecto (``next_seq`` en ``ticket_projects``).
- El workflow del proyecto define estados (con grupo abierto/hecho/cancelado) y, si hay
  ``transiciones``, solo esas están permitidas; vacío = todas.
- Asignar a un **agente** publica una instrucción en su bus (abre su turno de trabajo);
  asignar a una **persona** le deja un aviso en su bandeja. Los watchers reciben aviso
  en cada comentario/transición.
- Los **automatismos** del proyecto se evalúan tras crear/transicionar/asignar/comentar;
  acciones encadenadas con guardarraíl de profundidad para evitar bucles.
"""
from __future__ import annotations

import random
import re
import uuid
from datetime import datetime, timedelta
from typing import Any, Optional

from sqlalchemy import and_, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.logger import get_logger
from app.core.tenancy import current_tenant_id
from app.models.agent import Agent
from app.models.tenant import TenantMembership
from app.models.ticket import (
    ASSIGN_STRATEGIES,
    AUTOMATION_ACTIONS,
    AUTOMATION_TRIGGERS,
    CONDITION_OPS,
    DEFAULT_CATALOGS,
    DEFAULT_WORKFLOW,
    LINK_KINDS,
    STATUS_GROUP_CANCELLED,
    STATUS_GROUP_DONE,
    STATUS_GROUP_OPEN,
    STATUS_GROUP_PAUSE,
    TICKET_PRIORITIES,
    TICKET_TYPES,
    Ticket,
    TicketAttachment,
    TicketAutomation,
    TicketCalendar,
    TicketComment,
    TicketEvent,
    TicketGroup,
    TicketGroupMember,
    TicketLink,
    TicketProject,
    TicketQueue,
    TicketSlaPolicy,
    TicketSprint,
    TicketTimeEntry,
)
from app.models.user import User
from app.services import ticket_sla as sla

logger = get_logger(__name__)

MAX_AUTOMATION_DEPTH = 3
KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]{1,15}$")


class TicketError(Exception):
    pass


def _iso(d: datetime | None) -> str | None:
    return d.isoformat() + "Z" if d else None


def _now() -> datetime:
    return datetime.utcnow()


# ─────────────────────────── workflow ───────────────────────────


def workflow(project: TicketProject) -> dict[str, Any]:
    wf = project.workflow if isinstance(project.workflow, dict) else {}
    estados = wf.get("estados") or DEFAULT_WORKFLOW["estados"]
    return {
        "estados": estados,
        "transiciones": wf.get("transiciones") or [],
        "estado_inicial": wf.get("estado_inicial") or estados[0]["id"],
    }


def status_ids(project: TicketProject) -> list[str]:
    return [str(s.get("id")) for s in workflow(project)["estados"] if s.get("id")]


def status_group(project: TicketProject, status: str) -> str:
    for s in workflow(project)["estados"]:
        if s.get("id") == status:
            return s.get("grupo") or "abierto"
    return "abierto"


def closed_groups() -> tuple[str, ...]:
    return (STATUS_GROUP_DONE, STATUS_GROUP_CANCELLED)


def live_groups() -> tuple[str, ...]:
    return (STATUS_GROUP_OPEN, STATUS_GROUP_PAUSE)


# ─────────────────────────── catálogos (campos estructurados) ───────────────────────────


def catalogs(project: TicketProject) -> dict[str, Any]:
    cat = project.catalogs if isinstance(project.catalogs, dict) else {}
    merged = dict(DEFAULT_CATALOGS)
    merged.update({k: v for k, v in cat.items() if v is not None})
    return merged


def _catalog_check(project: TicketProject, key: str, value: str | None, label: str) -> str | None:
    """Campos estructurados: lista vacía del catálogo = campo libre; con entradas, valida."""
    if value in (None, ""):
        return None
    options = catalogs(project).get(key)
    if isinstance(options, dict):
        if value not in options:
            raise TicketError(f"{label} «{value}» no está en el catálogo ({', '.join(options) or 'vacío'})")
    elif options and value not in options:
        raise TicketError(f"{label} «{value}» no válido ({', '.join(options)})")
    return value


def validate_structured(project: TicketProject, fields: dict) -> dict:
    """Normaliza y valida contra catálogos los campos estructurados del ticket."""
    out = dict(fields)
    out["category"] = _catalog_check(project, "categorias", out.get("category"), "Categoría")
    out["subcategory"] = out.get("subcategory") or None
    if out["subcategory"]:
        subs = (catalogs(project)["categorias"] or {}).get(out.get("category") or "")
        if isinstance(subs, list) and subs and out["subcategory"] not in subs:
            raise TicketError(f"Subcategoría «{out['subcategory']}» no cuelga de «{out['category']}»")
    out["service"] = _catalog_check(project, "servicios", out.get("service"), "Servicio")
    out["channel"] = _catalog_check(project, "canales", out.get("channel"), "Canal")
    out["impact"] = _catalog_check(project, "impactos", out.get("impact"), "Impacto")
    out["urgency"] = _catalog_check(project, "urgencias", out.get("urgency"), "Urgencia")
    out["root_cause"] = _catalog_check(project, "causas_raiz", out.get("root_cause"), "Causa raíz")
    out["resolution_code"] = _catalog_check(project, "codigos_resolucion", out.get("resolution_code"), "Código de resolución")
    out["reopen_reason"] = _catalog_check(project, "motivos_reapertura", out.get("reopen_reason"), "Motivo de reapertura")
    return out


def validate_transition(project: TicketProject, from_status: str, to_status: str) -> None:
    ids = status_ids(project)
    if to_status not in ids:
        raise TicketError(f"Estado «{to_status}» no existe en el workflow del proyecto (válidos: {', '.join(ids)})")
    trans = workflow(project)["transiciones"]
    if not trans:
        return
    allowed = any(
        (t.get("desde") in ("*", from_status)) and t.get("hacia") == to_status
        for t in trans
    )
    if not allowed:
        raise TicketError(f"Transición «{from_status} → {to_status}» no permitida por el workflow")


# ─────────────────────────── historial ───────────────────────────


def _event(db: Session, ticket: Ticket, kind: str, *, actor_kind: str = "sistema",
           actor_label: str = "CWP", field: str | None = None, old: Any = None,
           new: Any = None, text: str | None = None) -> None:
    db.add(TicketEvent(
        ticket_id=ticket.id, kind=kind, actor_kind=actor_kind, actor_label=actor_label,
        field=field, old_value=None if old is None else str(old),
        new_value=None if new is None else str(new), text=text,
    ))


# ─────────────────────────── actores y destinos ───────────────────────────


def agent_by_ref(db: Session, ref: str) -> Agent:
    low = (ref or "").strip().lower()
    a = db.query(Agent).filter(func.lower(Agent.slug) == low, Agent.enabled.is_(True)).first()
    if a is None:
        a = db.query(Agent).filter(func.lower(Agent.name) == low, Agent.enabled.is_(True)).first()
    if a is None:
        raise TicketError(f"No existe el agente «{ref}»")
    return a


def _user_in_tenant(db: Session, user_id) -> bool:
    """¿Es el usuario miembro activo del tenant actual? Sin contexto de tenant
    (system_scope) devuelve True: el llamador ya eligió saltarse el aislamiento."""
    tid = current_tenant_id()
    if not tid:
        return True
    return db.query(TenantMembership.id).filter(
        TenantMembership.tenant_id == tid,
        TenantMembership.user_id == str(user_id),
        TenantMembership.is_active.is_(True)).first() is not None


def user_by_ref(db: Session, ref: str) -> User:
    """Persona del tenant actual por email o nombre visible. Exige membresía:
    asignar/notificar a usuarios de otra empresa sería una fuga."""
    low = (ref or "").strip().lower()
    u = db.query(User).filter(func.lower(User.email) == low, User.is_active.is_(True)).first()
    if u is None:
        for cand in db.query(User).filter(User.is_active.is_(True)).all():
            if cand.display_name.lower() == low:
                u = cand
                break
    if u is None or not _user_in_tenant(db, u.id):
        raise TicketError(f"No existe la persona «{ref}»")
    return u


def resolve_assignee(db: Session, ref: str | None) -> tuple[str | None, str | None, str]:
    """«slug»/«nombre» de agente o email/nombre de persona → (agent_id, user_id, etiqueta)."""
    if not ref:
        return None, None, ""
    raw = str(ref).strip()
    if not raw:
        return None, None, ""
    if raw.startswith("agente:"):
        a = agent_by_ref(db, raw[7:])
        return str(a.id), None, a.name
    if raw.startswith("usuario:") or raw.startswith("persona:"):
        u = user_by_ref(db, raw.split(":", 1)[1])
        return None, str(u.id), u.display_name
    low = raw.lower()
    a = db.query(Agent).filter(func.lower(Agent.slug) == low, Agent.enabled.is_(True)).first()
    if a is not None:
        return str(a.id), None, a.name
    u = db.query(User).filter(func.lower(User.email) == low, User.is_active.is_(True)).first()
    if u is not None:
        return None, str(u.id), u.display_name
    try:
        a = agent_by_ref(db, raw)
        return str(a.id), None, a.name
    except TicketError:
        pass
    u = user_by_ref(db, raw)
    return None, str(u.id), u.display_name


def directory(db: Session) -> list[dict[str, Any]]:
    """Destinos de asignación: agentes activos y personas activas de la empresa."""
    out = [
        {"tipo": "agente", "ref": a.slug, "nombre": a.name, "descripcion": (a.mission or "")[:160]}
        for a in db.query(Agent).filter(Agent.enabled.is_(True)).order_by(Agent.name).all()
    ]
    out += [
        {"tipo": "usuario", "ref": u.email, "nombre": u.display_name, "descripcion": ""}
        for u in db.query(User).filter(User.is_active.is_(True)).order_by(User.email).all()
    ]
    return out


# ─────────────────────────── notificaciones ───────────────────────────


def notify_assignee(db: Session, ticket: Ticket, *, actor_label: str = "CWP") -> None:
    """Avisa al asignado: al agente por el bus (abre su turno), a la persona en su bandeja."""
    if ticket.assignee_agent_id:
        agent = db.get(Agent, ticket.assignee_agent_id)
        if agent and agent.enabled:
            from app.services import agent_bus

            agent_bus.publish(
                db,
                sender_kind="sistema", sender_label="Tickets",
                recipient=agent.slug, kind="instruccion",
                subject=f"Ticket {ticket.code}: {ticket.title}",
                body=(
                    f"Se te ha asignado el ticket {ticket.code} «{ticket.title}» "
                    f"(prioridad {ticket.priority}, proyecto {ticket.project.key}).\n\n"
                    f"{ticket.description or ''}\n\n"
                    "Usa ticket_ver para verlo completo, ticket_comentar para dejar avances "
                    "y ticket_transicionar para moverlo de estado."
                ),
                data={"ticket_id": str(ticket.id), "ticket_code": ticket.code},
                priority="alta" if ticket.priority in ("alta", "critica") else "normal",
            )
    elif ticket.assignee_user_id:
        _notify_users(
            db, [str(ticket.assignee_user_id)], kind="accion",
            title=f"Ticket {ticket.code} asignado: {ticket.title}",
            body=f"{actor_label} te ha asignado este ticket (prioridad {ticket.priority}).",
            ticket=ticket,
        )


def _notify_users(db: Session, user_ids: list[str], *, kind: str, title: str,
                  body: str | None, ticket: Ticket) -> None:
    from app.services import notices

    # Solo uuids de miembros activos del tenant: un ref basura (email, id de otra
    # empresa) no debe llegar a agent_notices.user_id (FK uuid) ni generar avisos.
    uids = [str(u) for u in user_ids if u and _is_uuid(str(u))]
    tid = current_tenant_id()
    if tid and uids:
        valid = {str(r[0]) for r in db.query(TenantMembership.user_id).filter(
            TenantMembership.tenant_id == tid,
            TenantMembership.user_id.in_(uids),
            TenantMembership.is_active.is_(True)).all()}
        uids = [u for u in uids if u in valid]
    if not uids:
        return
    notices.notify(
        db, kind=kind, title=title, body=body, user_ids=uids,
        link={"tipo": "ticket", "id": str(ticket.id)}, source="sistema",
        dedupe_key=f"ticket:{ticket.id}:{kind}:{title[:40]}",
    )


def _watcher_user_ids(db: Session, ticket: Ticket, exclude_user_id: str | None = None) -> list[str]:
    ids: set[str] = set()
    if ticket.reporter_user_id:
        ids.add(str(ticket.reporter_user_id))
    if ticket.assignee_user_id:
        ids.add(str(ticket.assignee_user_id))
    for w in ticket.watchers or []:
        if isinstance(w, dict) and w.get("tipo") == "usuario" and w.get("ref"):
            ids.add(str(w["ref"]))
    ids.discard(str(exclude_user_id) if exclude_user_id else None)
    return sorted(i for i in ids if i)


def notify_change(db: Session, ticket: Ticket, *, what: str, actor_label: str,
                  exclude_user_id: str | None = None) -> None:
    _notify_users(
        db, _watcher_user_ids(db, ticket, exclude_user_id), kind="aviso",
        title=f"{ticket.code}: {what}", body=f"{actor_label} · {ticket.title}",
        ticket=ticket,
    )


# ─────────────────────────── proyectos ───────────────────────────


def create_project(db: Session, *, key: str, name: str, description: str | None = None,
                   lead_user_id: str | None = None, workflow: dict | None = None,
                   department_id: str | None = None) -> TicketProject:
    key = (key or "").strip().upper()
    if not KEY_RE.match(key):
        raise TicketError("La clave del proyecto debe ser 2-16 caracteres: letras, números o «_» (empieza por letra)")
    if db.query(TicketProject).filter(func.upper(TicketProject.key) == key).first():
        raise TicketError(f"Ya existe un proyecto con la clave «{key}»")
    p = TicketProject(key=key, name=(name or key).strip(), description=description,
                      lead_user_id=lead_user_id or None,
                      workflow=workflow or dict(DEFAULT_WORKFLOW))
    if department_id:
        p.department_id = department_id
    validate_workflow(p.workflow)
    db.add(p)
    db.flush()
    ensure_default_queues(db, p)   # colas de sistema desde el nacimiento del proyecto
    return p


def validate_workflow(wf: dict) -> None:
    estados = (wf or {}).get("estados") or []
    ids = [s.get("id") for s in estados]
    if not estados or len(ids) != len(set(ids)) or not all(ids):
        raise TicketError("El workflow necesita una lista de estados con «id» únicos")
    if not any(s.get("grupo") in (STATUS_GROUP_DONE, STATUS_GROUP_CANCELLED) for s in estados):
        raise TicketError("El workflow necesita al menos un estado de cierre (grupo hecho/cancelado)")
    for t in (wf.get("transiciones") or []):
        if t.get("hacia") not in ids or (t.get("desde") != "*" and t.get("desde") not in ids):
            raise TicketError(f"Transición no válida en el workflow: {t}")


def by_pk(db: Session, model: Any, raw: str | None) -> Any:
    """Lookup por PK solo cuando el ref es un UUID válido: evita el cast de
    referencias legibles («SOP», «SOP-1») a uuid en Postgres."""
    try:
        return db.get(model, uuid.UUID(str(raw)))
    except (ValueError, AttributeError, TypeError):
        return None


def get_project(db: Session, ref: str) -> TicketProject:
    raw = (ref or "").strip()
    p = by_pk(db, TicketProject, raw)
    if p is None:
        p = db.query(TicketProject).filter(func.upper(TicketProject.key) == raw.upper()).first()
    if p is None:
        raise TicketError(f"Proyecto «{ref}» no encontrado")
    return p


def project_out(db: Session, p: TicketProject) -> dict[str, Any]:
    wf = workflow(p)
    lead = db.get(User, p.lead_user_id) if p.lead_user_id else None
    counts = dict(
        db.query(Ticket.status, func.count(Ticket.id))
        .filter(Ticket.project_id == p.id).group_by(Ticket.status).all()
    )
    return {
        "id": str(p.id), "clave": p.key, "nombre": p.name, "descripcion": p.description,
        "departamento_id": str(p.department_id) if p.department_id else None,
        "responsable": lead.display_name if lead else None,
        "workflow": wf, "activo": p.active,
        "catalogos": catalogs(p), "ventana_reapertura_dias": int(p.reopen_window_days or 30),
        "tickets": sum(counts.values()), "por_estado": counts,
        "sprints": [sprint_out(s) for s in p.sprints if s.status != "cerrado"],
        "automatismos": [automation_out(a) for a in p.automations],
        "creado": _iso(p.created_at),
    }


# ─────────────────────────── tickets ───────────────────────────


def _next_code(db: Session, project: TicketProject) -> str:
    code = f"{project.key}-{project.next_seq}"
    project.next_seq = int(project.next_seq or 1) + 1
    return code


def get_ticket(db: Session, ref: str) -> Ticket:
    raw = (ref or "").strip()
    t = by_pk(db, Ticket, raw)
    if t is None:
        t = db.query(Ticket).filter(func.upper(Ticket.code) == raw.upper()).first()
    if t is None:
        raise TicketError(f"Ticket «{ref}» no encontrado")
    return t


def create_ticket(db: Session, *, project: TicketProject, title: str,
                  description: str | None = None, type: str = "tarea",
                  priority: str = "normal", assignee: str | None = None,
                  reporter_user: User | None = None, reporter_agent: Agent | None = None,
                  sprint_id: str | None = None, epic_id: str | None = None,
                  points: float | None = None, labels: list[str] | None = None,
                  due_at: datetime | None = None, source: str = "cwp",
                  external_ref: str | None = None,
                  parent_id: str | None = None, links: list[dict] | None = None,
                  _depth: int = 0, **structured) -> Ticket:
    title = (title or "").strip()
    if len(title) < 3:
        raise TicketError("El título necesita al menos 3 caracteres")
    type = (type or "tarea").lower()
    if type not in TICKET_TYPES:
        raise TicketError(f"Tipo «{type}» no válido ({', '.join(TICKET_TYPES)})")
    priority = (priority or "normal").lower()
    if priority not in TICKET_PRIORITIES:
        raise TicketError(f"Prioridad «{priority}» no válida ({', '.join(TICKET_PRIORITIES)})")
    if sprint_id:
        sp = db.get(TicketSprint, sprint_id)
        if sp is None or str(sp.project_id) != str(project.id):
            raise TicketError("El sprint no existe o no es de este proyecto")
    sf = validate_structured(project, structured)
    parent = get_ticket(db, str(parent_id)) if parent_id else None
    t = Ticket(
        code=_next_code(db, project), project_id=project.id, type=type,
        title=title, description=description, status=workflow(project)["estado_inicial"],
        priority=priority, points=points, labels=list(labels or []),
        reporter_user_id=reporter_user.id if reporter_user else None,
        reporter_agent_id=reporter_agent.id if reporter_agent else None,
        reporter_label=(
            reporter_user.display_name if reporter_user
            else reporter_agent.name if reporter_agent else "Sistema"
        ),
        sprint_id=sprint_id or None, epic_id=epic_id or None, due_at=due_at,
        source=source, external_ref=external_ref,
        parent_id=parent.id if parent else None,
        category=sf.get("category"), subcategory=sf.get("subcategory"),
        service=sf.get("service"), channel=sf.get("channel") or "consola",
        impact=sf.get("impact"), urgency=sf.get("urgency"),
        client=structured.get("client"), provider=structured.get("provider"),
        location=structured.get("location"), cost_center=structured.get("cost_center"),
        requester_tz=structured.get("requester_tz"),
        rank=_now().timestamp(),
    )
    # Segregación por departamento: el ticket hereda la del proyecto; si el
    # proyecto es general (NULL) el ticket también lo es (visible para todos).
    if project.department_id is not None:
        t.department_id = project.department_id
    else:
        from app.core.tenancy import mark_general
        mark_general(t)
    if assignee:
        agent_id, user_id, label = resolve_assignee(db, assignee)
        t.assignee_agent_id, t.assignee_user_id, t.assignee_label = agent_id, user_id, label
        t.first_assigned_at = _now()
    db.add(t)
    for attempt in range(3):
        try:
            with db.begin_nested():
                db.flush()
            break
        except IntegrityError as exc:
            # Colisión de código por creación concurrente: el savepoint deja la
            # sesión sana y reintentamos con el siguiente número de secuencia.
            if "uq_tickets_tenant_code" not in str(exc) or attempt == 2:
                raise
            t.code = _next_code(db, project)
    sla.apply_sla(db, t)
    for link in links or []:
        link_tickets(db, t, str(link.get("destino")), str(link.get("tipo") or "relacionada"),
                     actor_label=t.reporter_label or "CWP", _depth=_depth + 1)
    _event(db, t, "creacion",
           actor_kind="agente" if reporter_agent else "persona" if reporter_user else "sistema",
           actor_label=t.reporter_label or "CWP", text=f"Ticket creado ({type}, prioridad {priority})")
    if assignee:
        _event(db, t, "asignacion", actor_kind="sistema", actor_label=t.reporter_label or "CWP",
               field="assignee", old="sin asignar", new=t.assignee_label)
        notify_assignee(db, t, actor_label=t.reporter_label or "CWP")
    db.flush()
    run_automations(db, t, "al_crear", actor_label=t.reporter_label or "CWP", _depth=_depth)
    return t


def update_ticket(db: Session, ticket: Ticket, *, actor_label: str = "CWP",
                  actor_kind: str = "persona", _depth: int = 0, **fields) -> Ticket:
    editable = {"title", "description", "priority", "points", "due_at", "type",
                "client", "provider", "location", "cost_center", "requester_tz",
                "assignee_tz", "parent_id", "sprint_id"}
    structured = {"category", "subcategory", "service", "channel",
                  "impact", "urgency", "root_cause", "resolution_code"}
    renamed = {"titulo": "title", "descripcion": "description", "prioridad": "priority",
               "puntos": "points", "plazo": "due_at", "tipo": "type",
               "categoria": "category", "subcategoria": "subcategory",
               "servicio": "service", "canal": "channel", "impacto": "impact",
               "urgencia": "urgency", "causa_raiz": "root_cause",
               "codigo_resolucion": "resolution_code", "centro_coste": "cost_center",
               "cliente": "client", "proveedor": "provider", "ubicacion": "location",
               "zona_solicitante": "requester_tz"}
    changes: list[tuple[str, Any, Any]] = []
    sla_affected = False
    for k, v in fields.items():
        col = renamed.get(k, k)
        if col in structured:
            v = validate_structured(ticket.project, {col: v}).get(col)
        if col in ("parent_id", "sprint_id"):
            v = str(v) if v else None
        if (col in editable or col in structured) and getattr(ticket, col) != v:
            changes.append((col, getattr(ticket, col), v))
            setattr(ticket, col, v)
            if col in ("priority", "service", "client"):
                sla_affected = True
    if "labels" in fields or "etiquetas" in fields:
        labels = fields.get("labels", fields.get("etiquetas"))
        if labels is not None and list(labels) != (ticket.labels or []):
            changes.append(("labels", ticket.labels, list(labels)))
            ticket.labels = list(labels)
    if "epic_id" in fields and fields["epic_id"] is not None and str(fields["epic_id"]) != str(ticket.epic_id or ""):
        epic = get_ticket(db, str(fields["epic_id"]))
        if epic.type != "epica":
            raise TicketError(f"{epic.code} no es una épica")
        changes.append(("epic_id", ticket.epic_id, epic.id))
        ticket.epic_id = epic.id
    for col, old, new in changes:
        _event(db, ticket, "edicion", actor_kind=actor_kind, actor_label=actor_label,
               field=col, old=old, new=new)
    if sla_affected:
        # Recalcular conservando el objetivo original (auditable).
        sla.recalc_sla(db, ticket)
        _event(db, ticket, "sistema", actor_kind="sistema", actor_label="SLA",
               text="SLA recalculado tras cambio de prioridad/servicio/cliente")
    if changes or sla_affected:
        ticket.updated_at = _now()
    return ticket


REOPEN_MODES = ("continuar", "reiniciar")


def transition(db: Session, ticket: Ticket, to_status: str, *, actor_label: str = "CWP",
               actor_kind: str = "persona", note: str | None = None,
               resolucion: str | None = None, causa: str | None = None,
               motivo: str | None = None, reopen_mode: str = "continuar",
               _depth: int = 0) -> Ticket:
    """Cambia de estado aplicando la calidad del dato y el reloj de SLA.

    - Entrar en un estado «hecho» exige ``resolucion`` (código del catálogo).
    - Entrar en «cerrado» exige ``causa`` (o la resolución ya registrada).
    - Salir de un estado final hacia uno vivo = **reapertura**: exige ``motivo``
      catalogado dentro de la ventana del proyecto; fuera de ventana toca crear
      un ticket nuevo vinculado (recurrencia), y aquí se rechaza.
    - Entrar/salir de estados «pausa» congela/reanuda el reloj de SLA.
    """
    to_status = (to_status or "").strip().lower().replace(" ", "_")
    if to_status == ticket.status:
        return ticket
    project = ticket.project
    validate_transition(project, ticket.status, to_status)
    old, now = ticket.status, _now()
    old_group = status_group(project, old)
    new_group = status_group(project, to_status)

    reopened = old_group in closed_groups() and new_group in live_groups()
    if reopened:
        motivos = catalogs(project).get("motivos_reapertura") or []
        if not motivo:
            raise TicketError(f"Reabrir exige un motivo catalogado ({', '.join(motivos)})")
        if motivos and motivo not in motivos:
            raise TicketError(f"Motivo de reapertura «{motivo}» no válido ({', '.join(motivos)})")
        window = int(project.reopen_window_days or 30)
        ref = ticket.closed_at or ticket.resolved_at
        if ref and (now - ref).days > window:
            raise TicketError(
                f"Fuera de la ventana de reapertura ({window} días desde el {ref.date()}). "
                "Crea un ticket nuevo vinculado como recurrencia.")
        if reopen_mode not in REOPEN_MODES:
            raise TicketError(f"Modo de reapertura «{reopen_mode}» no válido ({', '.join(REOPEN_MODES)})")

    if new_group == STATUS_GROUP_DONE and not ticket.resolved_at and not resolucion and not ticket.resolution_code:
        codigos = catalogs(project).get("codigos_resolucion") or []
        raise TicketError(f"Resolver exige un código de resolución ({', '.join(codigos)})")
    if resolucion:
        ticket.resolution_code = _catalog_check(project, "codigos_resolucion", resolucion, "Código de resolución")
    if causa:
        ticket.root_cause = _catalog_check(project, "causas_raiz", causa, "Causa raíz")
    if to_status == "cerrado" and not (ticket.resolution_code or resolucion or causa):
        raise TicketError("Cerrar exige causa o código de resolución registrado")

    ticket.status = to_status
    if new_group == STATUS_GROUP_PAUSE and old_group != STATUS_GROUP_PAUSE:
        sla.pause_clock(ticket, now)
        _event(db, ticket, "sla_pausa", actor_kind="sistema", actor_label="SLA",
               field="sla", old="corriendo", new="pausado")
    elif old_group == STATUS_GROUP_PAUSE and new_group != STATUS_GROUP_PAUSE:
        sla.resume_clock(db, ticket, now)
        _event(db, ticket, "sla_reanuda", actor_kind="sistema", actor_label="SLA",
               field="sla", old="pausado", new="corriendo")

    if reopened:
        ticket.reopened_count = int(ticket.reopened_count or 0) + 1
        ticket.reopen_reason = motivo
        ticket.reopen_mode = reopen_mode
        if reopen_mode == "reiniciar":
            # TTR del último ciclo: el reloj de resolución empieza de cero.
            ticket.resolved_at = None
        else:
            ticket.resolved_at = None  # se fijará en la próxima resolución
        _event(db, ticket, "reapertura", actor_kind=actor_kind, actor_label=actor_label,
               field="reapertura", old=old, new=to_status,
               text=f"motivo={motivo} · modo={reopen_mode} · ciclo {ticket.reopened_count}")

    if new_group in closed_groups():
        if new_group == STATUS_GROUP_DONE and ticket.resolved_at is None:
            ticket.resolved_at = now
        if to_status == "cerrado" and ticket.closed_at is None:
            ticket.closed_at = now
        # Resuelto/cerrado: el reloj deja de correr (y la pausa, si la hubiera, se contabiliza).
        sla.resume_clock(db, ticket, now)
    else:
        ticket.resolved_at = None
    ticket.updated_at = now
    _event(db, ticket, "transicion", actor_kind=actor_kind, actor_label=actor_label,
           field="status", old=old, new=to_status, text=note)
    sla.check_breach(db, ticket, now=now, on_breach=lambda k, t: _event(
        db, t, "sla_incumplido", actor_kind="sistema", actor_label="SLA",
        field=f"sla_{k}", new="incumplido"))
    notify_change(db, ticket, what=f"{old} → {to_status}", actor_label=actor_label,
                  exclude_user_id=None)
    db.flush()
    run_automations(db, ticket, "al_transicionar", actor_label=actor_label,
                    context={"estado_destino": to_status}, _depth=_depth)
    if reopened:
        run_automations(db, ticket, "al_reabrir", actor_label=actor_label,
                        context={"estado_destino": to_status, "motivo": motivo,
                                 "modo": reopen_mode}, _depth=_depth)
    return ticket


def assign(db: Session, ticket: Ticket, assignee: str | None, *, actor_label: str = "CWP",
           actor_kind: str = "persona", _depth: int = 0) -> Ticket:
    agent_id, user_id, label = resolve_assignee(db, assignee)
    old = ticket.assignee_label or "sin asignar"
    ticket.assignee_agent_id, ticket.assignee_user_id, ticket.assignee_label = agent_id, user_id, label
    if label and ticket.first_assigned_at is None:
        ticket.first_assigned_at = _now()
    ticket.updated_at = _now()
    _event(db, ticket, "asignacion", actor_kind=actor_kind, actor_label=actor_label,
           field="assignee", old=old, new=label or "sin asignar")
    if label:
        notify_assignee(db, ticket, actor_label=actor_label)
    db.flush()
    run_automations(db, ticket, "al_asignar", actor_label=actor_label, _depth=_depth)
    return ticket


def comment(db: Session, ticket: Ticket, body: str, *, author_label: str,
            author_user: User | None = None, author_agent: Agent | None = None,
            internal: bool = False,
            _depth: int = 0) -> TicketComment:
    body = (body or "").strip()
    if not body:
        raise TicketError("El comentario está vacío")
    c = TicketComment(
        ticket_id=ticket.id, body=body, author_label=author_label, internal=bool(internal),
        author_user_id=author_user.id if author_user else None,
        author_agent_id=author_agent.id if author_agent else None,
    )
    db.add(c)
    # FRT: primera respuesta humana pública (notas internas no cuentan).
    if author_user and not internal and ticket.first_response_at is None:
        ticket.first_response_at = _now()
        _event(db, ticket, "primera_respuesta", actor_kind="persona", actor_label=author_label,
               field="first_response_at", new=_iso(ticket.first_response_at))
    _event(db, ticket, "comentario", actor_kind="agente" if author_agent else "persona",
           actor_label=author_label, text=body[:200])
    ticket.updated_at = _now()
    notify_change(db, ticket, what="nuevo comentario", actor_label=author_label,
                  exclude_user_id=str(author_user.id) if author_user else None)
    db.flush()
    run_automations(db, ticket, "al_comentar", actor_label=author_label, _depth=_depth)
    return c


def move_to_sprint(db: Session, ticket: Ticket, sprint_id: str | None,
                   *, actor_label: str = "CWP", actor_kind: str = "persona") -> Ticket:
    if sprint_id:
        sp = db.get(TicketSprint, sprint_id)
        if sp is None or str(sp.project_id) != str(ticket.project_id):
            raise TicketError("El sprint no existe o no es de este proyecto")
        label = sp.name
    else:
        sp = None
        label = "backlog"
    old = db.get(TicketSprint, ticket.sprint_id).name if ticket.sprint_id else "backlog"
    if str(ticket.sprint_id or "") == str(sprint_id or ""):
        return ticket
    ticket.sprint_id = sprint_id
    ticket.updated_at = _now()
    _event(db, ticket, "sprint", actor_kind=actor_kind, actor_label=actor_label,
           field="sprint", old=old, new=label)
    return ticket


# ─────────────────────────── sprints ───────────────────────────


def create_sprint(db: Session, *, project: TicketProject, name: str, goal: str | None = None,
                  starts_at: datetime | None = None, ends_at: datetime | None = None) -> TicketSprint:
    name = (name or "").strip()
    if not name:
        raise TicketError("El sprint necesita un nombre")
    sp = TicketSprint(project_id=project.id, name=name, goal=goal,
                      starts_at=starts_at, ends_at=ends_at, status="futuro")
    db.add(sp)
    db.flush()
    return sp


def start_sprint(db: Session, sprint: TicketSprint) -> TicketSprint:
    if sprint.status != "futuro":
        raise TicketError("Solo se puede arrancar un sprint en estado «futuro»")
    active = db.query(TicketSprint).filter(
        TicketSprint.project_id == sprint.project_id, TicketSprint.status == "activo").first()
    if active:
        raise TicketError(f"Ya hay un sprint activo: «{active.name}». Ciérralo primero.")
    sprint.status = "activo"
    sprint.starts_at = sprint.starts_at or _now()
    return sprint


def close_sprint(db: Session, sprint: TicketSprint, *, actor_label: str = "CWP") -> TicketSprint:
    if sprint.status != "activo":
        raise TicketError("Solo se puede cerrar un sprint activo")
    sprint.status = "cerrado"
    for t in db.query(Ticket).filter(Ticket.sprint_id == sprint.id).all():
        if status_group(t.project, t.status) not in closed_groups():
            t.sprint_id = None
            _event(db, t, "sprint", actor_kind="sistema", actor_label=actor_label,
                   field="sprint", old=sprint.name, new="backlog",
                   text="Devuelto al backlog al cerrar el sprint")
    return sprint


def sprint_out(s: TicketSprint) -> dict[str, Any]:
    return {
        "id": str(s.id), "nombre": s.name, "objetivo": s.goal, "estado": s.status,
        "inicio": _iso(s.starts_at), "fin": _iso(s.ends_at),
    }


# ─────────────────────────── automatismos ───────────────────────────


_SLA_ORDER = {"incumplido": 4, "escalado": 3, "aviso": 2, "en_curso": 1, "cumplido": 0}
# «en_riesgo» (JSM "at risk") = reloj en aviso o escalado, aún no incumplido.
_SLA_RISK = ("aviso", "escalado")


def _sla_worst(db: Session, ticket: Ticket, context: dict) -> str:
    """Peor estado de los dos relojes: cumplido · en_curso · aviso · escalado ·
    incumplido (``sin_sla`` si el ticket no tiene relojes)."""
    cache = context.setdefault("sla_cache", {})
    st = sla.sla_status(db, ticket, cache=cache)
    estados = [c["estado"] for c in (st.get("respuesta"), st.get("resolucion")) if c]
    if not estados:
        return "sin_sla"
    return max(estados, key=lambda e: _SLA_ORDER.get(e, 0))


def _days_in_status(db: Session, ticket: Ticket, ctx: dict | None = None) -> float:
    if ctx is not None and "dias_en_estado" in ctx:
        return ctx["dias_en_estado"]
    last = (db.query(func.max(TicketEvent.created_at))
            .filter(TicketEvent.ticket_id == ticket.id,
                    TicketEvent.kind.in_(("transicion", "reapertura", "creacion")))
            .scalar())
    v = 0.0 if last is None else max(0.0, (_now() - last).total_seconds() / 86400.0)
    if ctx is not None:
        ctx["dias_en_estado"] = v
    return v


def _cond_actual(db: Session, ticket: Ticket, campo: str, context: dict) -> Any:
    if campo == "estado_destino":
        return context.get("estado_destino", "")
    if campo == "asignado_tipo":
        return "agente" if ticket.assignee_agent_id else "usuario" if ticket.assignee_user_id else "nadie"
    if campo == "sin_asignar":
        return not ticket.assignee_label
    if campo == "sla_estado":
        return _sla_worst(db, ticket, context)
    if campo == "vencido":
        return bool(ticket.due_at and ticket.due_at <= _now())
    if campo == "reopened_count":
        return int(ticket.reopened_count or 0)
    if campo == "dias_sin_actualizar":
        return max(0.0, (_now() - (ticket.updated_at or ticket.created_at)).total_seconds() / 86400.0)
    if campo == "dias_en_estado":
        return _days_in_status(db, ticket, context)
    if campo == "etiqueta":
        return [str(e).lower() for e in (ticket.labels or [])]
    if campo == "titulo_contiene":
        return (ticket.title or "").lower()
    return {
        "tipo": ticket.type, "prioridad": ticket.priority, "estado": ticket.status,
        "categoria": ticket.category, "subcategoria": ticket.subcategory,
        "servicio": ticket.service, "canal": ticket.channel, "cliente": ticket.client,
        "proveedor": ticket.provider, "ubicacion": ticket.location,
        "impacto": ticket.impact, "urgencia": ticket.urgency,
        "resolucion": ticket.resolution_code, "motivo_reapertura": ticket.reopen_reason,
        "asignado": ticket.assignee_label, "fuente": ticket.source,
    }.get(campo)


def _condition_ok(db: Session, ticket: Ticket, cond: dict, context: dict) -> bool:
    """Condición ``{campo, op, valor}`` — back-compat con ``{campo, es}`` (op=es).

    ops: es · no_es · contiene · no_contiene · en (valor=lista) · mayor · menor ·
    vacio · no_vacio. Campos calculados: sla_estado, vencido, sin_asignar,
    reopened_count, dias_sin_actualizar, dias_en_estado."""
    campo = (cond or {}).get("campo")
    if not campo:
        return False
    op = str(cond.get("op") or ("es" if "es" in cond else "es")).lower()
    if op not in CONDITION_OPS:
        return False
    esperado = cond.get("valor", cond.get("es"))
    if campo == "titulo_contiene":
        op = "contiene"

    actual = _cond_actual(db, ticket, campo, context)
    if op == "vacio":
        return actual in (None, "", [], 0) or actual is False
    if op == "no_vacio":
        return not (actual in (None, "", [], 0) or actual is False)

    if isinstance(actual, bool):
        truth = str(esperado).lower() in ("1", "true", "si", "sí", "yes")
        return actual == truth if op == "es" else actual != truth
    if isinstance(actual, (int, float)):
        try:
            num = float(esperado)
        except (TypeError, ValueError):
            return False
        if op == "es":
            return actual == num
        if op == "no_es":
            return actual != num
        if op == "mayor":
            return actual > num
        if op == "menor":
            return actual < num
        return False
    if isinstance(actual, list):
        low = [str(e).lower() for e in (esperado if isinstance(esperado, list) else [esperado])]
        have = [str(e).lower() for e in actual]
        if op == "es":
            return bool(set(low) & set(have))
        if op == "no_es":
            return not set(low) & set(have)
        if op == "en":
            return bool(set(low) & set(have))
        return False

    a = str(actual or "").lower()
    if op == "es":
        return a == str(esperado or "").lower()
    if op == "no_es":
        return a != str(esperado or "").lower()
    if op == "contiene":
        return str(esperado or "").lower() in a
    if op == "no_contiene":
        return str(esperado or "").lower() not in a
    if op == "en":
        vals = esperado if isinstance(esperado, list) else [esperado]
        return a in [str(v).lower() for v in vals]
    if op == "mayor":
        return a > str(esperado or "").lower()
    if op == "menor":
        return a < str(esperado or "").lower()
    return False


def run_automations(db: Session, ticket: Ticket, trigger: str, *, actor_label: str,
                    context: dict | None = None, _depth: int = 0) -> None:
    """Evalúa las reglas del proyecto para ``trigger``. Las acciones que mutan el ticket
    vuelven a disparar automatismos, con tope ``MAX_AUTOMATION_DEPTH`` anti-bucles."""
    if _depth >= MAX_AUTOMATION_DEPTH:
        logger.warning("Automatismos: tope de profundidad alcanzado",
                       extra_data={"ticket": ticket.code, "trigger": trigger})
        return
    ctx = dict(context or {})
    rules = (
        db.query(TicketAutomation)
        .filter(TicketAutomation.project_id == ticket.project_id,
                TicketAutomation.trigger == trigger,
                TicketAutomation.enabled.is_(True))
        .order_by(TicketAutomation.created_at)
        .all()
    )
    for rule in rules:
        try:
            # SAVEPOINT: si una acción rompe una sentencia SQL, Postgres aborta la
            # transacción entera; el savepoint la restaura y la regla se marca
            # fallida sin arrastrar al ticket.
            with db.begin_nested():
                conds = rule.conditions or []
                if conds:
                    checks = [_condition_ok(db, ticket, c, ctx) for c in conds]
                    hit = any(checks) if getattr(rule, "match", "todas") == "cualquiera" else all(checks)
                    if not hit:
                        continue
                _event(db, ticket, "automatismo", actor_kind="sistema", actor_label=f"Regla «{rule.name}»",
                       text=f"trigger {trigger}")
                for action in rule.actions or []:
                    _run_action(db, ticket, action, actor_label=actor_label, _depth=_depth)
        except Exception as exc:  # noqa: BLE001 — una regla rota no rompe el ticket
            logger.warning("Automatismo falló", extra_data={"rule": rule.name, "error": str(exc)})
            _event(db, ticket, "automatismo", actor_kind="sistema",
                   actor_label=f"Regla «{rule.name}»", text=f"error: {_exc_brief(exc)}")


def _exc_brief(exc: Exception) -> str:
    """Primera línea del error para el event log: sin SQL ni parámetros internos."""
    msg = str(exc).splitlines()[0] if str(exc) else type(exc).__name__
    return f"{type(exc).__name__}: {msg[:240]}"


def _run_action(db: Session, ticket: Ticket, action: dict, *, actor_label: str, _depth: int) -> None:
    tipo = (action or {}).get("tipo")
    if tipo == "asignar":
        auto_assign(db, ticket, str(action.get("grupo") or ""),
                    strategy=str(action.get("estrategia") or ""), _depth=_depth)
    elif tipo == "asignar_agente":
        assign(db, ticket, "agente:" + str(action.get("slug") or ""), actor_label="Automatismo",
               actor_kind="sistema", _depth=_depth + 1)
    elif tipo == "editar_campo":
        _edit_field(db, ticket, str(action.get("campo") or ""), action.get("valor"))
    elif tipo == "escalar":
        _escalate(db, ticket, str(action.get("a") or "lead"),
                  str(action.get("mensaje") or ""))
    elif tipo == "pausar_sla":
        sla.pause_clock(ticket, _now())
        _event(db, ticket, "sla_pausa", actor_kind="sistema", actor_label="Automatismo",
               field="sla", old="corriendo", new="pausado")
    elif tipo == "reanudar_sla":
        sla.resume_clock(db, ticket, _now())
        _event(db, ticket, "sla_reanuda", actor_kind="sistema", actor_label="Automatismo",
               field="sla", old="pausado", new="corriendo")
    elif tipo == "vincular":
        link_tickets(db, ticket, str(action.get("destino") or ""),
                     str(action.get("tipo_vinculo") or action.get("vinculo") or "relacionada"),
                     actor_label="Automatismo", actor_kind="sistema", _depth=_depth + 1)
    elif tipo == "crear_subtarea":
        create_ticket(db, project=ticket.project,
                      title=str(action.get("titulo") or f"Subtarea de {ticket.code}"),
                      type=str(action.get("tipo_ticket") or "tarea"),
                      priority=ticket.priority, parent_id=str(ticket.id),
                      description=ticket.description,
                      _depth=_depth + 1)
    elif tipo == "enviar_bus":
        from app.services import agent_bus

        destino = str(action.get("destino") or "")
        agent_bus.publish(
            db, sender_kind="sistema", sender_label="Tickets",
            recipient=destino or None, channel=str(action.get("canal") or "") or None,
            kind="aviso", subject=f"Ticket {ticket.code}: {ticket.title}",
            body=str(action.get("mensaje") or f"El ticket {ticket.code} («{ticket.title}») está en estado «{ticket.status}»."),
            data={"ticket_id": str(ticket.id), "ticket_code": ticket.code},
        )
    elif tipo == "notificar_usuario":
        uid = str(action.get("user_id") or "")
        _notify_users(db, [uid] if uid else _watcher_user_ids(db, ticket), kind="aviso",
                      title=f"{ticket.code}: {action.get('mensaje') or ticket.title}",
                      body=str(action.get("mensaje") or ""), ticket=ticket)
    elif tipo == "comentar":
        comment(db, ticket, str(action.get("texto") or ""), author_label="Automatismo",
                _depth=_depth + 1)
    elif tipo == "transicionar":
        transition(db, ticket, str(action.get("estado") or ""), actor_label="Automatismo",
                   actor_kind="sistema", _depth=_depth + 1)
    elif tipo == "etiquetar":
        etiqueta = str(action.get("etiqueta") or "").strip()
        labels = list(ticket.labels or [])
        if etiqueta and etiqueta not in labels:
            ticket.labels = labels + [etiqueta]
            _event(db, ticket, "automatismo", actor_kind="sistema", actor_label="Automatismo",
                   field="labels", new=etiqueta)
    elif tipo not in AUTOMATION_ACTIONS:
        raise TicketError(f"Acción de automatismo desconocida: {tipo}")


# ── asignación automática (equipos + estrategias, estilo JSM) ──

_EDITABLE_AUTOMATION = {"priority", "type", "category", "subcategory", "service",
                        "channel", "client", "provider", "location", "impact",
                        "urgency", "resolution_code", "root_cause", "cost_center"}
# Campos editables que son catálogos validados por proyecto.
_CATALOG_FIELD = {
    "category": ("categorias", "Categoría"), "service": ("servicios", "Servicio"),
    "channel": ("canales", "Canal"), "impact": ("impactos", "Impacto"),
    "urgency": ("urgencias", "Urgencia"), "root_cause": ("causas_raiz", "Causa raíz"),
    "resolution_code": ("codigos_resolucion", "Código de resolución"),
}


def _edit_field(db: Session, ticket: Ticket, campo: str, valor: Any) -> None:
    if campo not in _EDITABLE_AUTOMATION:
        raise TicketError(f"Campo «{campo}» no editable por automatismo "
                          f"({', '.join(sorted(_EDITABLE_AUTOMATION))})")
    v = None if valor in (None, "") else str(valor)
    if campo == "priority" and v is not None and v not in TICKET_PRIORITIES:
        raise TicketError(f"Prioridad «{v}» no válida ({', '.join(TICKET_PRIORITIES)})")
    if campo == "type" and v is not None and v not in TICKET_TYPES:
        raise TicketError(f"Tipo «{v}» no válido ({', '.join(TICKET_TYPES)})")
    if campo in _CATALOG_FIELD:
        key, label = _CATALOG_FIELD[campo]
        v = _catalog_check(ticket.project, key, v, label)
    if campo == "subcategory" and v:
        subs = (catalogs(ticket.project)["categorias"] or {}).get(ticket.category or "")
        if isinstance(subs, list) and subs and v not in subs:
            raise TicketError(f"Subcategoría «{v}» no cuelga de «{ticket.category}»")
    old = getattr(ticket, campo)
    if str(old or "") == str(v or ""):
        return
    setattr(ticket, campo, v)
    ticket.updated_at = _now()
    _event(db, ticket, "edicion", actor_kind="sistema", actor_label="Automatismo",
           field=campo, old=None if old is None else str(old),
           new=None if valor is None else str(valor))


def _escalate(db: Session, ticket: Ticket, a: str, mensaje: str) -> None:
    """Aviso de escalado: al lead del proyecto o a un usuario concreto."""
    if a in ("lead", "lider", ""):
        uid = ticket.project.lead_user_id
        if not uid:
            raise TicketError("El proyecto no tiene lead configurado")
        _notify_users(db, [str(uid)], kind="accion",
                      title=f"Escalado {ticket.code}: {ticket.title}",
                      body=mensaje or f"El ticket {ticket.code} requiere atención.", ticket=ticket)
    else:
        u = db.get(User, a) if _is_uuid(a) else user_by_ref(db, a)
        if u is None or not _user_in_tenant(db, u.id):
            raise TicketError(f"Destino de escalado «{a}» no encontrado")
        _notify_users(db, [str(u.id)], kind="accion",
                      title=f"Escalado {ticket.code}: {ticket.title}",
                      body=mensaje or f"El ticket {ticket.code} requiere atención.", ticket=ticket)


def auto_assign(db: Session, ticket: Ticket, group_ref: str, *,
                strategy: str = "", _depth: int = 0) -> Ticket:
    """Asigna el ticket a un miembro del equipo según la estrategia del grupo
    (o la dada): round_robin · menos_carga · aleatorio · capacidad · por_skill."""
    # FOR UPDATE: el cursor last_member_idx del round-robin se lee y escribe en
    # la misma fila; sin bloqueo dos asignaciones concurrentes eligen al mismo.
    group_q = (db.query(TicketGroup)
               .filter(TicketGroup.project_id == ticket.project_id)
               .with_for_update())
    if _is_uuid(group_ref):
        group = group_q.filter(or_(TicketGroup.id == group_ref,
                                   func.lower(TicketGroup.name) == group_ref.lower())).first()
    else:
        group = group_q.filter(func.lower(TicketGroup.name) == group_ref.lower()).first()
    if group is None:
        raise TicketError(f"Equipo de asignación «{group_ref}» no encontrado")
    members = list(group.members or [])
    if not members:
        raise TicketError(f"El equipo «{group.name}» no tiene miembros")

    strategy = (strategy or group.strategy or "round_robin").lower()
    if strategy not in ASSIGN_STRATEGIES:
        raise TicketError(f"Estrategia «{strategy}» no válida ({', '.join(ASSIGN_STRATEGIES)})")

    # Carga actual: tickets vivos por miembro (un GROUP BY).
    closed = _closed_statuses(ticket.project)
    loads = {str(uid): n for uid, n in
             db.query(Ticket.assignee_user_id, func.count())
             .filter(Ticket.project_id == ticket.project_id,
                     Ticket.status.notin_(closed) if closed else True,
                     Ticket.assignee_user_id.isnot(None))
             .group_by(Ticket.assignee_user_id).all()}
    loads.update({str(aid): n for aid, n in
                  db.query(Ticket.assignee_agent_id, func.count())
                  .filter(Ticket.project_id == ticket.project_id,
                          Ticket.status.notin_(closed) if closed else True,
                          Ticket.assignee_agent_id.isnot(None))
                  .group_by(Ticket.assignee_agent_id).all()})

    def load(m: TicketGroupMember) -> int:
        return loads.get(str(m.user_id or m.agent_id), 0)

    candidates = members
    if strategy == "por_skill":
        needles = {str(x).lower() for x in
                   (ticket.category, ticket.subcategory, ticket.service) if x}
        skilled = [m for m in members if needles & {str(s).lower() for s in (m.skills or [])}]
        candidates = skilled or members          # nadie especializado → cae al resto
        strategy = "menos_carga"                 # y entre ellos, el menos cargado
    if strategy == "capacidad":
        free = [m for m in members if m.max_open is None or load(m) < m.max_open]
        if not free:
            raise TicketError(f"Todos los miembros de «{group.name}» están a tope de capacidad")
        candidates = free
        strategy = "menos_carga"

    if strategy == "round_robin":
        idx = (group.last_member_idx + 1) % len(members)
        chosen = members[idx]
        group.last_member_idx = idx
    elif strategy == "aleatorio":
        chosen = random.choice(candidates)
    else:  # menos_carga
        chosen = min(candidates, key=load)

    if chosen.agent_id:
        ref = f"agente:{_agent_slug_of(db, chosen.agent_id)}"
    else:
        u = db.get(User, chosen.user_id)
        if u is None:
            raise TicketError(f"Miembro {chosen.user_id} ya no existe")
        ref = f"usuario:{u.email}"
    _event(db, ticket, "automatismo", actor_kind="sistema",
           actor_label="Automatismo",
           text=f"asignar → {chosen.label or ref} ({group.name}, {strategy})")
    return assign(db, ticket, ref, actor_label="Automatismo", actor_kind="sistema",
                  _depth=_depth + 1)


def _agent_slug_of(db: Session, agent_id) -> str:
    a = db.get(Agent, agent_id)
    return a.slug if a else str(agent_id)


def _closed_statuses(project: TicketProject) -> set[str]:
    return {s["id"] for s in workflow(project)["estados"] if s.get("grupo") in closed_groups()}


# ── colas guardadas (queues JSM) ──

DEFAULT_QUEUES = [
    {"name": "Sin asignar", "filters": {"sin_asignar": True}, "builtin": True},
    {"name": "SLA incumplido", "filters": {"sla": "incumplido"}, "builtin": True},
    {"name": "En pausa (tercero)", "filters": {"grupo_estado": "pausa"}, "builtin": True},
    {"name": "Críticas abiertas", "filters": {"prioridad": "critica"}, "builtin": True},
    {"name": "Sin tocar >7 días", "filters": {"dias_sin_actualizar": 7}, "builtin": True},
]


def ensure_default_queues(db: Session, project: TicketProject) -> int:
    """Siembra las colas de sistema si el proyecto no tiene ninguna. Devuelve
    cuántas creó para que el llamador decida si hay que commitear."""
    if db.query(TicketQueue.id).filter(TicketQueue.project_id == project.id).first():
        return 0
    for i, spec in enumerate(DEFAULT_QUEUES):
        db.add(TicketQueue(project_id=project.id, name=spec["name"],
                           filters=spec["filters"], sort_order=i,
                           builtin=spec["builtin"]))
    db.flush()
    return len(DEFAULT_QUEUES)


def list_queues(db: Session, project: TicketProject) -> list[dict[str, Any]]:
    ensure_default_queues(db, project)
    return [queue_out(q) for q in
            db.query(TicketQueue).filter(TicketQueue.project_id == project.id)
            .order_by(TicketQueue.sort_order, TicketQueue.name).all()]


def queue_out(q: TicketQueue) -> dict[str, Any]:
    return {"id": str(q.id), "nombre": q.name, "filtros": q.filters or {},
            "orden": q.sort_order, "sistema": q.builtin}


def _queue_sql(q, project: TicketProject, f: dict):
    """Predicados de la cola traducidos a SQL (los dinámicos van después en Python)."""
    closed = _closed_statuses(project)
    scope = f.get("scope") or ("cerrados" if f.get("grupo_estado") in closed_groups() else "abiertos")
    if scope == "abiertos" and closed:
        q = q.filter(Ticket.status.notin_(closed))
    elif scope == "cerrados":
        q = q.filter(Ticket.status.in_(closed)) if closed else q.filter(False)
    if f.get("estado"):
        q = q.filter(Ticket.status == f["estado"])
    if f.get("prioridad"):
        q = q.filter(Ticket.priority == f["prioridad"])
    if f.get("tipo"):
        q = q.filter(Ticket.type == f["tipo"])
    for campo, col in (("categoria", Ticket.category), ("servicio", Ticket.service),
                       ("canal", Ticket.channel), ("cliente", Ticket.client),
                       ("proveedor", Ticket.provider), ("impacto", Ticket.impact),
                       ("urgencia", Ticket.urgency)):
        if f.get(campo):
            q = q.filter(col == f[campo])
    if f.get("sin_asignar"):
        q = q.filter(or_(Ticket.assignee_label.is_(None), Ticket.assignee_label == ""))
    elif f.get("asignado"):
        q = q.filter(Ticket.assignee_label == f["asignado"])
    if f.get("sla") == "incumplido":
        now = datetime.utcnow()
        q = q.filter(or_(
            Ticket.sla_response_breached.is_(True), Ticket.sla_resolution_breached.is_(True),
            and_(Ticket.sla_response_due.isnot(None), Ticket.sla_response_due <= now,
                 Ticket.first_response_at.is_(None)),
            and_(Ticket.sla_resolution_due.isnot(None), Ticket.sla_resolution_due <= now,
                 Ticket.resolved_at.is_(None))))
    if f.get("vencido"):
        q = q.filter(Ticket.due_at.isnot(None), Ticket.due_at <= datetime.utcnow())
    if f.get("dias_sin_actualizar"):
        q = q.filter(Ticket.updated_at <= datetime.utcnow() - timedelta(days=float(f["dias_sin_actualizar"])))
    if f.get("texto"):
        like = f"%{f['texto']}%"
        q = q.filter(or_(Ticket.code.ilike(like), Ticket.title.ilike(like),
                         Ticket.description.ilike(like)))
    return q


def queue_tickets(db: Session, queue: TicketQueue, *, limit: int = 300) -> list[Ticket]:
    project = queue.project
    f = dict(queue.filters or {})
    q = db.query(Ticket).options(joinedload(Ticket.project)).filter(Ticket.project_id == project.id)
    q = _queue_sql(q, project, f)
    tickets = q.order_by((Ticket.priority == "critica").desc(),
                         Ticket.updated_at.desc()).limit(2000).all()
    # Predicados que exigen cálculo por ticket (estado SLA corriente/riesgo, grupo pausa).
    sla_f = f.get("sla")
    if sla_f and sla_f != "incumplido":
        wanted = _SLA_RISK if sla_f == "en_riesgo" else (sla_f,)
        cache: dict = {}
        tickets = [t for t in tickets if _sla_worst(db, t, {"sla_cache": cache}) in wanted]
    if f.get("grupo_estado") and f["grupo_estado"] in live_groups():
        tickets = [t for t in tickets if status_group(project, t.status) == f["grupo_estado"]]
    return tickets[:limit]


def save_queue(db: Session, *, project: TicketProject, name: str,
               filters: dict | None = None, queue_id: str | None = None,
               sort_order: int = 0) -> TicketQueue:
    if queue_id:
        q = db.get(TicketQueue, queue_id)
        if q is None or str(q.project_id) != str(project.id):
            raise TicketError("Cola no encontrada")
        q.name, q.filters, q.sort_order = name.strip(), filters or {}, sort_order
        return q
    q = TicketQueue(project_id=project.id, name=name.strip(),
                    filters=filters or {}, sort_order=sort_order)
    db.add(q)
    db.flush()
    return q


def delete_queue(db: Session, queue_id: str) -> None:
    q = db.get(TicketQueue, queue_id)
    if q is None:
        raise TicketError("Cola no encontrada")
    db.delete(q)


# ── equipos de asignación ──

def group_out(g: TicketGroup) -> dict[str, Any]:
    return {
        "id": str(g.id), "nombre": g.name, "estrategia": g.strategy,
        "miembros": [
            {"id": str(m.id), "tipo": "agente" if m.agent_id else "usuario",
             "ref": str(m.agent_id or m.user_id), "nombre": m.label,
             "skills": m.skills or [], "max_abiertos": m.max_open}
            for m in g.members or []],
    }


def list_groups(db: Session, project: TicketProject) -> list[dict[str, Any]]:
    return [group_out(g) for g in
            db.query(TicketGroup).filter(TicketGroup.project_id == project.id)
            .options(selectinload(TicketGroup.members))
            .order_by(TicketGroup.name).all()]


def save_group(db: Session, *, project: TicketProject, name: str,
               strategy: str = "round_robin", members: list[dict] | None = None,
               group_id: str | None = None) -> TicketGroup:
    strategy = (strategy or "round_robin").lower()
    if strategy not in ASSIGN_STRATEGIES:
        raise TicketError(f"Estrategia «{strategy}» no válida ({', '.join(ASSIGN_STRATEGIES)})")
    if group_id:
        g = db.get(TicketGroup, group_id)
        if g is None or str(g.project_id) != str(project.id):
            raise TicketError("Equipo no encontrado")
        g.name, g.strategy = name.strip(), strategy
        g.members.clear()
        db.flush()
    else:
        g = TicketGroup(project_id=project.id, name=name.strip(), strategy=strategy)
        db.add(g)
        db.flush()
    for spec in members or []:
        m = TicketGroupMember(group_id=g.id, skills=list(spec.get("skills") or []),
                              max_open=spec.get("max_abiertos"))
        ref = str(spec.get("ref") or "")
        if spec.get("tipo") == "agente":
            a = db.get(Agent, ref) if _is_uuid(ref) else agent_by_ref(db, ref)
            if a is None:  # get con scope tenant: id de otra empresa → None
                raise TicketError(f"Miembro «{ref}» no encontrado")
            m.agent_id = str(a.id)
        else:
            u = (db.get(User, ref) if _is_uuid(ref) else user_by_ref(db, ref))
            if u is None or not _user_in_tenant(db, u.id):
                raise TicketError(f"Miembro «{ref}» no encontrado o fuera de la empresa")
            m.user_id = str(u.id)
        m.label = spec.get("nombre") or _member_label(db, m)
        db.add(m)
    db.flush()
    return g


def _is_uuid(v: str) -> bool:
    try:
        uuid.UUID(v)
        return True
    except ValueError:
        return False


def _member_label(db: Session, m: TicketGroupMember) -> str:
    if m.agent_id:
        a = db.get(Agent, m.agent_id)
        return a.name if a else str(m.agent_id)
    u = db.get(User, m.user_id)
    return u.display_name if u else str(m.user_id)


def delete_group(db: Session, group_id: str) -> None:
    g = db.get(TicketGroup, group_id)
    if g is None:
        raise TicketError("Equipo no encontrado")
    db.delete(g)


# ── triggers disparados por el ticker (programado · al_vencer · sla_riesgo) ──

def run_scheduled_automations(db: Session, *, now: datetime | None = None) -> dict[str, int]:
    """Barrido del ticker por tenant: reglas ``programado`` (cada N min) +
    triggers ``al_vencer`` y ``sla_riesgo`` sobre los tickets afectados."""
    now = now or _now()
    fired = {"programado": 0, "al_vencer": 0, "sla_riesgo": 0}

    for rule in db.query(TicketAutomation).filter(TicketAutomation.enabled.is_(True)):
        if rule.trigger == "programado":
            if not rule.schedule_min:
                continue
            last = rule.last_run_at or rule.created_at or now
            if (now - last).total_seconds() < rule.schedule_min * 60:
                continue
            rule.last_run_at = now
            for t in _programado_candidates(db, rule):
                try:
                    with db.begin_nested():
                        ctx: dict = {}
                        conds = rule.conditions or []
                        hit = (any if rule.match == "cualquiera" else all)(
                            _condition_ok(db, t, c, ctx) for c in conds) if conds else True
                        if not hit:
                            continue
                        _event(db, t, "automatismo", actor_kind="sistema",
                               actor_label=f"Regla «{rule.name}»", text="trigger programado")
                        for action in rule.actions or []:
                            _run_action(db, t, action, actor_label="Automatismo", _depth=0)
                        fired["programado"] += 1
                except Exception as exc:  # noqa: BLE001
                    logger.warning("Automatismo programado falló",
                                   extra_data={"rule": rule.name, "error": _exc_brief(exc)})
        elif rule.trigger == "al_vencer":
            for t in _rule_candidates(db, rule, now, due_window=True):
                fired["al_vencer"] += _fire_rule(db, rule, t, "al_vencer",
                                                 dedup_text="trigger al_vencer")
        elif rule.trigger == "sla_riesgo":
            for t in _rule_candidates(db, rule, now):
                fired["sla_riesgo"] += _fire_rule(db, rule, t, "sla_riesgo",
                                                  dedup_text="trigger sla_riesgo")
    return fired


_SWEEP_BATCH = 500


def _programado_candidates(db: Session, rule: TicketAutomation):
    """Tickets vivos del proyecto por lotes (keyset sobre ``id``). Las reglas
    ``programado`` evalúan condiciones arbitrarias y no admiten prefiltro SQL;
    paginar evita materializar miles de tickets por regla en cada tick."""
    closed = _closed_statuses(rule.project)
    last: Any = None
    while True:
        q = (db.query(Ticket).options(joinedload(Ticket.project))
             .filter(Ticket.project_id == rule.project_id))
        if closed:
            q = q.filter(Ticket.status.notin_(closed))
        if last is not None:
            q = q.filter(Ticket.id > str(last))
        batch = q.order_by(Ticket.id).limit(_SWEEP_BATCH).all()
        if not batch:
            return
        yield from batch
        last = batch[-1].id


def _rule_candidates(db: Session, rule: TicketAutomation, now: datetime,
                     due_window: bool = False) -> list[Ticket]:
    """Tickets vivos del proyecto de la regla; para ``al_vencer`` solo los que
    acaban de cruzar su vencimiento (ventana de 15 min para no repetir) y para
    ``sla_riesgo`` solo los que tienen algún reloj SLA todavía corriendo."""
    closed = _closed_statuses(rule.project)
    q = db.query(Ticket).options(joinedload(Ticket.project)) \
            .filter(Ticket.project_id == rule.project_id)
    if closed:
        q = q.filter(Ticket.status.notin_(closed))
    if due_window:
        q = q.filter(Ticket.due_at.isnot(None),
                     Ticket.due_at <= now,
                     Ticket.due_at >= now - timedelta(minutes=15))
    elif rule.trigger == "sla_riesgo":
        q = q.filter(or_(
            and_(Ticket.sla_response_due.isnot(None),
                 Ticket.first_response_at.is_(None),
                 Ticket.sla_response_breached.isnot(True)),
            and_(Ticket.sla_resolution_due.isnot(None),
                 Ticket.resolved_at.is_(None),
                 Ticket.sla_resolution_breached.isnot(True))))
    return q.all()


def _fire_rule(db: Session, rule: TicketAutomation, ticket: Ticket, trigger: str,
               dedup_text: str | None = None) -> int:
    """Evalúa condiciones y ejecuta acciones; dedup opcional por evento ya emitido."""
    try:
        if dedup_text and db.query(TicketEvent.id).filter(
                TicketEvent.ticket_id == ticket.id, TicketEvent.kind == "automatismo",
                TicketEvent.actor_label == f"Regla «{rule.name}»",
                TicketEvent.text == dedup_text).first():
            return 0
        if trigger == "sla_riesgo":
            ctx: dict = {}
            if _sla_worst(db, ticket, ctx) not in _SLA_RISK:
                return 0
        with db.begin_nested():
            ctx = {}
            conds = rule.conditions or []
            hit = (any if rule.match == "cualquiera" else all)(
                _condition_ok(db, ticket, c, ctx) for c in conds) if conds else True
            if not hit:
                return 0
            _event(db, ticket, "automatismo", actor_kind="sistema",
                   actor_label=f"Regla «{rule.name}»", text=f"trigger {trigger}")
            for action in rule.actions or []:
                _run_action(db, ticket, action, actor_label="Automatismo", _depth=0)
            return 1
    except Exception as exc:  # noqa: BLE001
        logger.warning("Trigger de barrido falló",
                       extra_data={"rule": rule.name, "trigger": trigger, "error": _exc_brief(exc)})
        return 0


def automation_out(a: TicketAutomation) -> dict[str, Any]:
    return {
        "id": str(a.id), "nombre": a.name, "trigger": a.trigger,
        "condiciones": a.conditions or [], "acciones": a.actions or [],
        "match": getattr(a, "match", "todas") or "todas",
        "cada_min": a.schedule_min, "ultima_corrida": _iso(a.last_run_at) if a.last_run_at else None,
        "activa": a.enabled, "creado": _iso(a.created_at),
    }


def validate_automation_spec(*, trigger: str, actions: list | None,
                             match: str, schedule_min: int | None) -> None:
    if trigger not in AUTOMATION_TRIGGERS:
        raise TicketError(f"Trigger «{trigger}» no válido ({', '.join(AUTOMATION_TRIGGERS)})")
    if match not in ("todas", "cualquiera"):
        raise TicketError("match debe ser «todas» o «cualquiera»")
    if trigger == "programado" and not (schedule_min and int(schedule_min) >= 5):
        raise TicketError("El trigger «programado» requiere cada_min ≥ 5")
    for a in actions or []:
        if a.get("tipo") not in AUTOMATION_ACTIONS:
            raise TicketError(f"Acción «{a.get('tipo')}» no válida ({', '.join(AUTOMATION_ACTIONS)})")


def create_automation(db: Session, *, project: TicketProject, name: str, trigger: str,
                      conditions: list | None = None, actions: list | None = None,
                      match: str = "todas", schedule_min: int | None = None) -> TicketAutomation:
    validate_automation_spec(trigger=trigger, actions=actions,
                             match=match, schedule_min=schedule_min)
    r = TicketAutomation(project_id=project.id, name=(name or "Regla").strip(), trigger=trigger,
                         conditions=list(conditions or []), actions=list(actions or []),
                         match=match, schedule_min=schedule_min)
    db.add(r)
    db.flush()
    return r


# ─────────────────────────── consultas ───────────────────────────


def list_tickets(db: Session, *, project: TicketProject | None = None,
                 scope: str = "abiertos", sprint: str | None = None,
                 assignee_user_id: str | None = None, assignee_agent_id: str | None = None,
                 status: str | None = None, text: str | None = None,
                 limit: int = 300) -> list[Ticket]:
    q = db.query(Ticket).options(joinedload(Ticket.project))
    if project is not None:
        q = q.filter(Ticket.project_id == project.id)
    if status:
        q = q.filter(Ticket.status == status)
    if sprint == "backlog":
        q = q.filter(Ticket.sprint_id.is_(None))
    elif sprint:
        try:
            q = q.filter(Ticket.sprint_id == uuid.UUID(sprint))
        except ValueError:
            return []
    if assignee_user_id:
        try:
            q = q.filter(Ticket.assignee_user_id == uuid.UUID(assignee_user_id))
        except ValueError:
            return []
    if assignee_agent_id:
        try:
            q = q.filter(Ticket.assignee_agent_id == uuid.UUID(assignee_agent_id))
        except ValueError:
            return []
    if text:
        like = f"%{text}%"
        q = q.filter(or_(Ticket.code.ilike(like), Ticket.title.ilike(like),
                         Ticket.description.ilike(like)))
    if project is not None:
        closed = {s["id"] for s in workflow(project)["estados"]
                  if s.get("grupo") in closed_groups()}
        if scope == "abiertos" and closed:
            q = q.filter(Ticket.status.notin_(closed))
        elif scope == "cerrados":
            q = q.filter(Ticket.status.in_(closed)) if closed else q.filter(False)
    tickets = q.order_by(Ticket.rank.desc(), Ticket.updated_at.desc()).limit(2000).all()
    if project is None:
        # Sin proyecto el grupo del estado depende del workflow de cada uno: filtro en Python.
        if scope == "abiertos":
            tickets = [t for t in tickets if status_group(t.project, t.status) not in closed_groups()]
        elif scope == "cerrados":
            tickets = [t for t in tickets if status_group(t.project, t.status) in closed_groups()]
    return tickets[:limit]


def board_columns(db: Session, project: TicketProject) -> list[dict[str, Any]]:
    """Columnas del tablero Kanban: estados del workflow con sus tickets del sprint activo
    (o sin sprint si no hay activo)."""
    active = db.query(TicketSprint).filter(
        TicketSprint.project_id == project.id, TicketSprint.status == "activo").first()
    q = (db.query(Ticket)
         .options(joinedload(Ticket.project), selectinload(Ticket.comments),
                  selectinload(Ticket.attachments))
         .filter(Ticket.project_id == project.id))
    if active:
        q = q.filter(Ticket.sprint_id == active.id)
    else:
        q = q.filter(Ticket.sprint_id.is_(None))
    scoped = q.order_by(Ticket.rank.desc()).all()
    ctx = _out_context(db, scoped)
    cols = []
    for st in workflow(project)["estados"]:
        ts = [t for t in scoped if t.status == st["id"]]
        cols.append({
            "id": st["id"], "nombre": st.get("nombre") or st["id"], "grupo": st.get("grupo"),
            "tickets": [ticket_out(db, t, ctx=ctx) for t in ts],
        })
    return cols


def mark_due_breaches(db: Session, *, now: datetime | None = None) -> int:
    """Marca ``breached`` y registra el evento ``sla_incumplido`` en los tickets
    cuyo plazo venció sin cumplirse. Lo ejecuta el ticker (barrido por tenant);
    las lecturas (``ticket_out``/``sla_status``) no escriben."""
    now = now or datetime.utcnow()
    stale = (db.query(Ticket)
             .filter(or_(
                 and_(Ticket.sla_response_due.isnot(None),
                      Ticket.sla_response_due <= now,
                      Ticket.first_response_at.is_(None),
                      Ticket.sla_response_breached.isnot(True)),
                 and_(Ticket.sla_resolution_due.isnot(None),
                      Ticket.sla_resolution_due <= now,
                      Ticket.resolved_at.is_(None),
                      Ticket.sla_resolution_breached.isnot(True))))
             .all())
    for t in stale:
        kinds: list[str] = []
        sla.check_breach(db, t, now=now, on_breach=lambda k, _t: kinds.append(k))
        for k in kinds:
            _event(db, t, "sla_incumplido", actor_kind="sistema", actor_label="SLA",
                   field=f"sla_{k}", new="incumplido")
        if kinds:  # una sola corrida por ticket aunque incumplan los dos relojes
            run_automations(db, t, "sla_incumplido", actor_label="SLA",
                            context={"reloj": "+".join(kinds)})
    if stale:
        db.flush()
    return len(stale)


def _out_context(db: Session, tickets: list[Ticket]) -> dict[str, Any]:
    """Contexto compartido al serializar muchos tickets: cache SLA + códigos de
    épica/padre resueltos en una sola query (evita el N+1 de ``ticket_out``)."""
    ids = {str(t.epic_id) for t in tickets if t.epic_id}
    ids |= {str(t.parent_id) for t in tickets if t.parent_id}
    refs: dict[str, str] = {}
    if ids:
        refs = {str(r.id): r.code for r in
                db.query(Ticket.id, Ticket.code).filter(Ticket.id.in_(ids))}
    return {"sla": {}, "refs": refs}


def _ref_code(db: Session, ref_id, ctx: Optional[dict]) -> Optional[str]:
    if ref_id is None:
        return None
    if ctx is not None:
        return ctx["refs"].get(str(ref_id))
    ref = db.get(Ticket, ref_id)
    return ref.code if ref else None


def ticket_out(db: Session, t: Ticket, *, full: bool = False,
               ctx: Optional[dict] = None) -> dict[str, Any]:
    out = {
        "id": str(t.id), "codigo": t.code, "proyecto": t.project.key,
        "proyecto_id": str(t.project_id), "tipo": t.type, "titulo": t.title,
        "descripcion": t.description, "estado": t.status,
        "estado_grupo": status_group(t.project, t.status), "prioridad": t.priority,
        "puntos": t.points, "etiquetas": t.labels or [],
        "asignado": t.assignee_label or None,
        "asignado_tipo": "agente" if t.assignee_agent_id else "usuario" if t.assignee_user_id else None,
        "asignado_agente_id": str(t.assignee_agent_id) if t.assignee_agent_id else None,
        "asignado_usuario_id": str(t.assignee_user_id) if t.assignee_user_id else None,
        "informador": t.reporter_label or None,
        "sprint_id": str(t.sprint_id) if t.sprint_id else None,
        "epica": _ref_code(db, t.epic_id, ctx),
        "padre": _ref_code(db, t.parent_id, ctx),
        "plazo": _iso(t.due_at), "origen": t.source, "ref_externa": t.external_ref,
        "creado": _iso(t.created_at), "actualizado": _iso(t.updated_at),
        "resuelto": _iso(t.resolved_at),
        "adjuntos": len(t.attachments or []),
        "comentarios": len([c for c in (t.comments or []) if not c.internal]),
        # campos estructurados y dimensiones
        "categoria": t.category, "subcategoria": t.subcategory, "servicio": t.service,
        "canal": t.channel, "impacto": t.impact, "urgencia": t.urgency,
        "causa_raiz": t.root_cause, "codigo_resolucion": t.resolution_code,
        "cliente": t.client, "proveedor": t.provider, "ubicacion": t.location,
        "centro_coste": t.cost_center,
        # hitos y reaperturas
        "primera_respuesta": _iso(t.first_response_at),
        "primera_asignacion": _iso(t.first_assigned_at),
        "cerrado": _iso(t.closed_at),
        "reaperturas": int(t.reopened_count or 0),
        "motivo_reapertura": t.reopen_reason, "modo_reapertura": t.reopen_mode,
        "pausa_seg": int(t.pause_seconds or 0),
        "csat": {"puntuacion": t.csat_score, "comentario": t.csat_comment, "fecha": _iso(t.csat_at)}
        if t.csat_score is not None else None,
        "sla": sla.sla_status(db, t, cache=ctx["sla"] if ctx else None),
    }
    if full:
        out["comentarios_detalle"] = [
            {"id": str(c.id), "autor": c.author_label, "texto": c.body, "fecha": _iso(c.created_at),
             "interna": bool(c.internal),
             "tipo": "agente" if c.author_agent_id else "persona"}
            for c in t.comments
        ]
        out["historial"] = [
            {"id": str(e.id), "tipo": e.kind, "actor": e.actor_label, "actor_tipo": e.actor_kind,
             "campo": e.field, "antes": e.old_value, "despues": e.new_value,
             "texto": e.text, "fecha": _iso(e.created_at)}
            for e in t.events
        ]
        out["adjuntos_detalle"] = [
            {"id": str(a.id), "nombre": a.filename, "content_type": a.content_type,
             "bytes": a.size_bytes, "autor": a.uploaded_by_label, "fecha": _iso(a.created_at)}
            for a in t.attachments
        ]
        out["vinculos"] = [
            {"id": str(l.id), "tipo": l.kind, "direccion": "hacia" if str(l.from_id) == str(t.id) else "desde",
             "ticket": (lambda o: {"id": str(o.id), "codigo": o.code, "titulo": o.title, "estado": o.status} if o else None)(
                 db.get(Ticket, l.to_id if str(l.from_id) == str(t.id) else l.from_id))}
            for l in db.query(TicketLink).filter(
                (TicketLink.from_id == t.id) | (TicketLink.to_id == t.id)).all()
        ]
        out["imputaciones"] = [
            {"id": str(e.id), "minutos": e.minutes, "nota": e.note, "actor": e.actor_label,
             "centro_coste": e.cost_center, "fecha": _iso(e.spent_at)}
            for e in db.query(TicketTimeEntry).filter(TicketTimeEntry.ticket_id == t.id)
            .order_by(TicketTimeEntry.spent_at.desc()).all()
        ]
        out["watchers"] = t.watchers or []
    return out


# ─────────────────────────── vínculos, imputaciones y CSAT ───────────────────────────


def link_tickets(db: Session, src: Ticket, destino: str, kind: str, *,
                 actor_label: str = "CWP", actor_kind: str = "persona", _depth: int = 0) -> TicketLink:
    kind = (kind or "relacionada").lower()
    if kind not in LINK_KINDS:
        raise TicketError(f"Vínculo «{kind}» no válido ({', '.join(LINK_KINDS)})")
    dst = get_ticket(db, destino)
    if str(dst.id) == str(src.id):
        raise TicketError("Un ticket no puede vincularse consigo mismo")
    if kind == "duplica":
        dup = db.query(TicketLink).filter(TicketLink.to_id == dst.id,
                                        TicketLink.kind == "duplica").first()
        if dup and str(dup.from_id) != str(src.id):
            raise TicketError(f"{dst.code} ya está marcado como duplicado de otro ticket")
    existing = db.query(TicketLink).filter(
        TicketLink.from_id == src.id, TicketLink.to_id == dst.id, TicketLink.kind == kind).first()
    if existing:
        return existing
    l = TicketLink(from_id=src.id, to_id=dst.id, kind=kind)
    db.add(l)
    _event(db, src, "vinculo", actor_kind=actor_kind, actor_label=actor_label,
           field="vinculo", new=f"{kind} → {dst.code}")
    _event(db, dst, "vinculo", actor_kind="sistema", actor_label="Tickets",
           field="vinculo", new=f"{kind} ← {src.code}")
    db.flush()
    return l


def unlink_tickets(db: Session, ticket: Ticket, link_id: str, *, actor_label: str = "CWP") -> None:
    l = by_pk(db, TicketLink, link_id)
    if l is None or (str(l.from_id) != str(ticket.id) and str(l.to_id) != str(ticket.id)):
        raise TicketError("Vínculo no encontrado")
    _event(db, ticket, "vinculo", actor_kind="persona", actor_label=actor_label,
           field="vinculo", old=f"{l.kind}")
    db.delete(l)
    db.flush()


def add_time_entry(db: Session, ticket: Ticket, *, minutes: int, note: str | None = None,
                   cost_center: str | None = None, spent_at: datetime | None = None,
                   actor_label: str = "CWP", actor_user: User | None = None,
                   actor_agent: Agent | None = None) -> TicketTimeEntry:
    if not minutes or minutes <= 0:
        raise TicketError("La imputación necesita minutos > 0")
    e = TicketTimeEntry(
        ticket_id=ticket.id, minutes=int(minutes), note=note,
        cost_center=cost_center or ticket.cost_center,
        spent_at=spent_at or _now(),
        actor_user_id=actor_user.id if actor_user else None,
        actor_agent_id=actor_agent.id if actor_agent else None,
        actor_label=actor_label,
    )
    db.add(e)
    _event(db, ticket, "imputacion", actor_kind="agente" if actor_agent else "persona",
           actor_label=actor_label, field="esfuerzo", new=f"+{int(minutes)} min")
    ticket.updated_at = _now()
    db.flush()
    return e


def rate_csat(db: Session, ticket: Ticket, *, score: int, comment_text: str | None = None,
              actor_label: str = "CWP") -> Ticket:
    if status_group(ticket.project, ticket.status) not in closed_groups():
        raise TicketError("La valoración se registra cuando el ticket está resuelto o cerrado")
    if not (1 <= int(score) <= 5):
        raise TicketError("La valoración CSAT es de 1 a 5")
    ticket.csat_score, ticket.csat_comment = int(score), comment_text
    ticket.csat_at = _now()
    _event(db, ticket, "csat", actor_kind="persona", actor_label=actor_label,
           field="csat", new=str(score))
    db.flush()
    return ticket


# ─────────────────────────── calendarios y políticas de SLA ───────────────────────────


def create_calendar(db: Session, *, name: str, timezone: str = "Europe/Madrid",
                    schedule: dict | None = None) -> TicketCalendar:
    try:
        sc = sla.validate_schedule(schedule or sla.DEFAULT_SCHEDULE_8_18)
    except ValueError as exc:
        raise TicketError(str(exc))
    c = TicketCalendar(name=(name or "").strip() or "Laborable", timezone=timezone or sla.DEFAULT_TZ,
                       schedule=sc)
    db.add(c)
    db.flush()
    return c


def create_policy(db: Session, *, priority: str, response_min: int | None,
                  resolution_min: int | None, project: TicketProject | None = None,
                  service: str | None = None, client: str | None = None,
                  calendar_id: str | None = None, warn_pct: int = 75,
                  escalate_pct: int = 90) -> TicketSlaPolicy:
    if priority not in TICKET_PRIORITIES:
        raise TicketError(f"Prioridad «{priority}» no válida")
    if response_min is None and resolution_min is None:
        raise TicketError("La política necesita al menos un objetivo (respuesta o resolución)")
    if calendar_id:
        cal = by_pk(db, TicketCalendar, calendar_id)
        if cal is None:
            raise TicketError("Calendario no encontrado")
    p = TicketSlaPolicy(
        project_id=project.id if project else None, priority=priority,
        service=service or None, client=client or None, calendar_id=calendar_id or None,
        response_min=response_min, resolution_min=resolution_min,
        warn_pct=int(warn_pct or 75), escalate_pct=int(escalate_pct or 90),
    )
    db.add(p)
    db.flush()
    return p


def update_policy(db: Session, policy: TicketSlaPolicy, fields: dict) -> TicketSlaPolicy:
    for k, v in fields.items():
        if k in ("response_min", "resolution_min", "warn_pct", "escalate_pct") and v is not None:
            setattr(p, {"response_min": "response_min", "resolution_min": "resolution_min",
                        "warn_pct": "warn_pct", "escalate_pct": "escalate_pct"}[k], int(v))
        elif k in ("service", "client", "priority", "calendar_id"):
            setattr(p, {"service": "service", "client": "client",
                        "priority": "priority", "calendar_id": "calendar_id"}[k], v or None)
        elif k == "active":
            p.active = bool(v)
    return p
