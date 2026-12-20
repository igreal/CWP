"""Tickets: seguimiento de trabajo entre equipos, personas y agentes (sustituto de Jira).

Un **proyecto** agrupa tickets con un prefijo de código (``SOP-123``) y su propio
**workflow**: la lista ordenada de estados y, opcionalmente, las transiciones permitidas.
Cada proyecto puede vivir en un departamento o ser de empresa (``department_id`` NULL).

Un **ticket** es la unidad: tipo (tarea · incidencia · historia · épica · bug), estado,
prioridad, asignado a **una persona o un agente**, informador, sprint, puntos y etiquetas.
Todo cambio queda en el **historial** (``ticket_events``); el texto se discute en
**comentarios** y los ficheros en **adjuntos** (almacén local, contenedor ``tickets``).

Los **sprints** son del proyecto: como mucho uno activo; el tablero muestra el sprint
activo y el backlog los tickets sin sprint. Los **automatismos** (``ticket_automations``)
son reglas por proyecto: trigger (al crear / al transicionar / al asignar) + condiciones
+ acciones (asignar a agente, avisar por el bus, comentar, transicionar, avisar a persona).

Los agentes trabajan tickets con las tools internas ``ticket_*``; asignarles un ticket
publica un mensaje en su bus y los avisos a personas usan la bandeja (``notices``).
"""
import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Unicode, UnicodeText, UniqueConstraint
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.core.db_types import GUID, PortableJSON
from app.core.tenancy import TenantScoped, DepartmentShared


def _uuid() -> str:
    return str(uuid.uuid4())


# ─────────────────────────── vocabulario ───────────────────────────

TICKET_TYPES = ("tarea", "incidencia", "historia", "epica", "bug")
TICKET_PRIORITIES = ("baja", "normal", "alta", "critica")

# Grupos de estado (para métricas, SLA y para saber si el ticket está "vivo").
STATUS_GROUP_OPEN = "abierto"      # pendiente, en curso, en revisión… (reloj de SLA corriendo)
STATUS_GROUP_PAUSE = "pausa"       # pendiente de cliente/tercero: el reloj de SLA se pausa
STATUS_GROUP_DONE = "hecho"        # resuelto, entregado
STATUS_GROUP_CANCELLED = "cancelado"
STATUS_GROUPS = (STATUS_GROUP_OPEN, STATUS_GROUP_PAUSE, STATUS_GROUP_DONE, STATUS_GROUP_CANCELLED)
# Estados «vivos»: ni hecho ni cancelado.
LIVE_GROUPS = (STATUS_GROUP_OPEN, STATUS_GROUP_PAUSE)

DEFAULT_WORKFLOW = {
    "estados": [
        {"id": "pendiente", "nombre": "Pendiente", "grupo": STATUS_GROUP_OPEN},
        {"id": "en_curso", "nombre": "En curso", "grupo": STATUS_GROUP_OPEN},
        {"id": "en_espera", "nombre": "En espera", "grupo": STATUS_GROUP_PAUSE},
        {"id": "en_revision", "nombre": "En revisión", "grupo": STATUS_GROUP_OPEN},
        {"id": "resuelto", "nombre": "Resuelto", "grupo": STATUS_GROUP_DONE},
        {"id": "cerrado", "nombre": "Cerrado", "grupo": STATUS_GROUP_DONE},
    ],
    # Vacío = todas las transiciones permitidas entre estados definidos.
    "transiciones": [],
    "estado_inicial": "pendiente",
}

# Catálogos por defecto del proyecto: campos estructurados (listas, no texto libre).
# Una lista vacía o ausente = campo libre; con entradas, el servicio valida el valor.
DEFAULT_CATALOGS = {
    "categorias": {},              # {"Hardware": ["Portátil", "Monitor"], "Software": [], ...}
    "servicios": [],
    "canales": ["consola", "correo", "telefono", "monitorizacion", "agente", "api"],
    "impactos": ["alto", "medio", "bajo"],
    "urgencias": ["alta", "media", "baja"],
    "causas_raiz": [],
    "codigos_resolucion": ["solucionado", "workaround", "duplicado",
                           "no_reproducible", "cancelado_por_solicitante", "derivado"],
    "motivos_reapertura": ["no_resuelto", "regresion", "incompleto", "nueva_informacion"],
}

# Tipos de vínculo entre tickets.
LINK_KINDS = ("duplica", "relacionada", "causa_raiz", "recurrencia", "cambio", "padre")

# Triggers y acciones de los automatismos.
AUTOMATION_TRIGGERS = ("al_crear", "al_transicionar", "al_asignar", "al_comentar",
                       "al_reabrir", "al_vencer", "sla_riesgo", "sla_incumplido", "programado")
AUTOMATION_ACTIONS = ("asignar", "asignar_agente", "editar_campo", "escalar", "enviar_bus",
                      "notificar_usuario", "comentar", "transicionar", "etiquetar",
                      "pausar_sla", "reanudar_sla", "vincular", "crear_subtarea")
ASSIGN_STRATEGIES = ("round_robin", "menos_carga", "aleatorio", "capacidad", "por_skill")
CONDITION_OPS = ("es", "no_es", "contiene", "no_contiene", "en", "mayor", "menor", "vacio", "no_vacio")


class TicketProject(DepartmentShared, TenantScoped, Base):
    __tablename__ = "ticket_projects"
    __table_args__ = (UniqueConstraint("tenant_id", "key", name="uq_ticket_projects_tenant_key"),)

    id = Column(GUID(), primary_key=True, default=_uuid)
    key = Column(String(16), nullable=False, index=True)          # prefijo del código: SOP → SOP-123
    name = Column(Unicode(200), nullable=False)
    description = Column(UnicodeText, nullable=True)
    lead_user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    workflow = Column(PortableJSON, nullable=False, default=lambda: dict(DEFAULT_WORKFLOW))
    catalogs = Column(PortableJSON, nullable=False, default=lambda: dict(DEFAULT_CATALOGS))
    reopen_window_days = Column(Integer, nullable=False, default=30)   # ventana de reapertura
    default_calendar_id = Column(GUID(), ForeignKey("ticket_calendars.id", ondelete="SET NULL"), nullable=True)
    next_seq = Column(Integer, nullable=False, default=1)
    active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    tickets = relationship("Ticket", back_populates="project")
    sprints = relationship("TicketSprint", back_populates="project", cascade="all, delete-orphan",
                           order_by="TicketSprint.created_at")
    automations = relationship("TicketAutomation", back_populates="project", cascade="all, delete-orphan")


class TicketSprint(TenantScoped, Base):
    __tablename__ = "ticket_sprints"

    id = Column(GUID(), primary_key=True, default=_uuid)
    project_id = Column(GUID(), ForeignKey("ticket_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(Unicode(200), nullable=False)
    goal = Column(UnicodeText, nullable=True)
    status = Column(String(16), nullable=False, default="futuro", index=True)  # futuro · activo · cerrado
    starts_at = Column(DateTime, nullable=True)
    ends_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    project = relationship("TicketProject", back_populates="sprints")


class Ticket(DepartmentShared, TenantScoped, Base):
    # DepartmentShared: hereda el departamento del proyecto al crearse; los de
    # proyectos generales (department_id NULL) los ven todos los departamentos.
    __tablename__ = "tickets"
    __table_args__ = (UniqueConstraint("tenant_id", "code", name="uq_tickets_tenant_code"),)

    id = Column(GUID(), primary_key=True, default=_uuid)
    code = Column(String(32), nullable=False, index=True)         # SOP-123
    project_id = Column(GUID(), ForeignKey("ticket_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    type = Column(String(16), nullable=False, default="tarea", index=True)
    title = Column(Unicode(300), nullable=False)
    description = Column(UnicodeText, nullable=True)
    status = Column(String(32), nullable=False, default="pendiente", index=True)
    priority = Column(String(12), nullable=False, default="normal", index=True)
    points = Column(Float, nullable=True)
    labels = Column(PortableJSON, nullable=False, default=list)
    watchers = Column(PortableJSON, nullable=False, default=list)  # [{tipo: usuario|agente, ref}]
    rank = Column(Float, nullable=False, default=0, index=True)    # orden en backlog/tablero
    # Asignación: una persona, un agente o nadie (cola del equipo).
    assignee_user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    assignee_agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="SET NULL"), nullable=True, index=True)
    assignee_label = Column(Unicode(200), nullable=False, default="")
    # Quién lo abre.
    reporter_user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reporter_agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="SET NULL"), nullable=True)
    reporter_label = Column(Unicode(200), nullable=False, default="")
    sprint_id = Column(GUID(), ForeignKey("ticket_sprints.id", ondelete="SET NULL"), nullable=True, index=True)
    epic_id = Column(GUID(), ForeignKey("tickets.id", ondelete="SET NULL"), nullable=True, index=True)
    parent_id = Column(GUID(), ForeignKey("tickets.id", ondelete="SET NULL"), nullable=True, index=True)
    due_at = Column(DateTime, nullable=True)
    source = Column(String(16), nullable=False, default="cwp")     # cwp · jira
    external_ref = Column(Unicode(120), nullable=True)             # clave origen en migraciones (Jira key)
    # Campos estructurados para reporting (listas del catálogo del proyecto).
    category = Column(Unicode(120), nullable=True, index=True)
    subcategory = Column(Unicode(120), nullable=True)
    service = Column(Unicode(120), nullable=True, index=True)
    channel = Column(String(24), nullable=True, default="consola", index=True)
    impact = Column(String(12), nullable=True)
    urgency = Column(String(12), nullable=True)
    root_cause = Column(Unicode(120), nullable=True)
    resolution_code = Column(String(40), nullable=True)
    reopen_reason = Column(String(40), nullable=True)
    reopen_mode = Column(String(12), nullable=True)                # continuar · reiniciar
    # Dimensiones de corte: cliente/sociedad, proveedor, ubicación y centro de coste.
    client = Column(Unicode(120), nullable=True, index=True)
    provider = Column(Unicode(120), nullable=True, index=True)
    location = Column(Unicode(120), nullable=True)
    cost_center = Column(Unicode(60), nullable=True)
    # Zonas horarias (UTC en timestamps; zona aparte para reporting local).
    requester_tz = Column(String(60), nullable=True)
    assignee_tz = Column(String(60), nullable=True)
    # Hitos temporales (UTC) — los calcula el servicio, no se escriben a mano.
    first_response_at = Column(DateTime, nullable=True)            # 1ª respuesta humana pública
    first_assigned_at = Column(DateTime, nullable=True)            # 1ª asignación a persona/agente
    closed_at = Column(DateTime, nullable=True)
    reopened_count = Column(Integer, nullable=False, default=0)
    # Motor de SLA: objetivos, plazos, pausas e incumplimiento.
    sla_paused_at = Column(DateTime, nullable=True)                # reloj pausado desde…
    pause_seconds = Column(Integer, nullable=False, default=0)     # pausa acumulada, seg. naturales (métrica propia)
    pause_work_seconds = Column(Integer, nullable=False, default=0)  # pausa en tiempo laboral (reloj SLA)
    sla_response_due = Column(DateTime, nullable=True)
    sla_resolution_due = Column(DateTime, nullable=True)
    sla_response_target_min = Column(Integer, nullable=True)       # objetivo vigente
    sla_resolution_target_min = Column(Integer, nullable=True)
    sla_response_target_min_orig = Column(Integer, nullable=True)  # objetivo original (cambios de prioridad)
    sla_resolution_target_min_orig = Column(Integer, nullable=True)
    sla_response_breached = Column(Boolean, nullable=False, default=False)
    sla_resolution_breached = Column(Boolean, nullable=False, default=False)
    sla_breach_reason = Column(Unicode(300), nullable=True)        # causa/atribución del incumplimiento
    # Satisfacción al cierre.
    csat_score = Column(Integer, nullable=True)                    # 1-5
    csat_comment = Column(UnicodeText, nullable=True)
    csat_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    resolved_at = Column(DateTime, nullable=True)

    project = relationship("TicketProject", back_populates="tickets")
    comments = relationship("TicketComment", back_populates="ticket", cascade="all, delete-orphan",
                            order_by="TicketComment.created_at")
    events = relationship("TicketEvent", back_populates="ticket", cascade="all, delete-orphan",
                          order_by="TicketEvent.created_at")
    attachments = relationship("TicketAttachment", back_populates="ticket", cascade="all, delete-orphan")


class TicketComment(TenantScoped, Base):
    __tablename__ = "ticket_comments"

    id = Column(GUID(), primary_key=True, default=_uuid)
    ticket_id = Column(GUID(), ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    author_user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    author_agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="SET NULL"), nullable=True)
    author_label = Column(Unicode(200), nullable=False, default="")
    body = Column(UnicodeText, nullable=False)
    internal = Column(Boolean, nullable=False, default=False)      # nota interna: no cuenta como respuesta pública
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    ticket = relationship("Ticket", back_populates="comments")


class TicketEvent(TenantScoped, Base):
    """Historial: cada cambio de campo, transición, asignación o evento del ticket."""

    __tablename__ = "ticket_events"

    id = Column(GUID(), primary_key=True, default=_uuid)
    ticket_id = Column(GUID(), ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    kind = Column(String(24), nullable=False)                     # creacion · transicion · asignacion · edicion · sprint · sistema
    actor_kind = Column(String(12), nullable=False, default="sistema")  # persona · agente · sistema
    actor_label = Column(Unicode(200), nullable=False, default="CWP")
    field = Column(String(40), nullable=True)
    old_value = Column(UnicodeText, nullable=True)
    new_value = Column(UnicodeText, nullable=True)
    text = Column(UnicodeText, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    ticket = relationship("Ticket", back_populates="events")


class TicketAttachment(TenantScoped, Base):
    """Adjunto de un ticket: fichero en el almacén local (contenedor ``tickets``)."""

    __tablename__ = "ticket_attachments"

    id = Column(GUID(), primary_key=True, default=_uuid)
    ticket_id = Column(GUID(), ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    file_ref = Column(Unicode(500), nullable=False)
    filename = Column(Unicode(300), nullable=False)
    content_type = Column(String(120), nullable=True)
    size_bytes = Column(Integer, nullable=False, default=0)
    uploaded_by_label = Column(Unicode(200), nullable=False, default="")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    ticket = relationship("Ticket", back_populates="attachments")


class TicketAutomation(TenantScoped, Base):
    """Regla de automatización de un proyecto.

    ``trigger``: al_crear · al_transicionar · al_asignar · al_comentar.
    ``conditions``: [{campo, es}] evaluadas con AND (campos: tipo, prioridad, estado,
    estado_destino, asignado_tipo, etiqueta, titulo_contiene).
    ``actions``: [{tipo, ...params}]: asignar_agente{slug} · enviar_bus{destino|canal,
    mensaje} · notificar_usuario{user_id, mensaje} · comentar{texto} ·
    transicionar{estado} · etiquetar{etiqueta}.
    """

    __tablename__ = "ticket_automations"

    id = Column(GUID(), primary_key=True, default=_uuid)
    project_id = Column(GUID(), ForeignKey("ticket_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(Unicode(200), nullable=False)
    trigger = Column(String(24), nullable=False, default="al_crear")
    conditions = Column(PortableJSON, nullable=False, default=list)
    actions = Column(PortableJSON, nullable=False, default=list)
    match = Column(String(8), nullable=False, default="todas")       # todas (AND) · cualquiera (OR)
    schedule_min = Column(Integer, nullable=True)                    # trigger programado: cada N minutos
    last_run_at = Column(DateTime, nullable=True)                    # última corrida del trigger programado
    enabled = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    project = relationship("TicketProject", back_populates="automations")


class TicketQueue(TenantScoped, Base):
    """Cola guardada de un proyecto (equivalente a las queues de JSM):
    un filtro nombrado sobre tickets — p.ej. «sin asignar», «SLA incumplido».

    ``filters``: {scope, prioridad, tipo, categoria, servicio, canal, cliente,
                  asignado_ref, sin_asignar, sla (incumplido|en_riesgo|corriendo),
                  texto, dias_sin_actualizar}."""

    __tablename__ = "ticket_queues"

    id = Column(GUID(), primary_key=True, default=_uuid)
    project_id = Column(GUID(), ForeignKey("ticket_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(Unicode(120), nullable=False)
    filters = Column(PortableJSON, nullable=False, default=dict)
    sort_order = Column(Integer, nullable=False, default=0)
    builtin = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    project = relationship("TicketProject", backref="queues")


class TicketGroup(TenantScoped, Base):
    """Equipo de asignación de un proyecto: lista ordenable de miembros
    (personas y agentes) para auto-asignación por estrategia."""

    __tablename__ = "ticket_groups"

    id = Column(GUID(), primary_key=True, default=_uuid)
    project_id = Column(GUID(), ForeignKey("ticket_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(Unicode(120), nullable=False)
    strategy = Column(String(24), nullable=False, default="round_robin")
    last_member_idx = Column(Integer, nullable=False, default=-1)    # cursor round-robin
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    project = relationship("TicketProject", backref="groups")
    members = relationship("TicketGroupMember", back_populates="group",
                           cascade="all, delete-orphan", order_by="TicketGroupMember.id")


class TicketGroupMember(TenantScoped, Base):
    __tablename__ = "ticket_group_members"

    id = Column(GUID(), primary_key=True, default=_uuid)
    group_id = Column(GUID(), ForeignKey("ticket_groups.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=True, index=True)
    label = Column(Unicode(200), nullable=False, default="")
    skills = Column(PortableJSON, nullable=False, default=list)      # categorías/servicios que atiende (por_skill)
    max_open = Column(Integer, nullable=True)                        # tope de tickets abiertos (estrategia capacidad)

    group = relationship("TicketGroup", back_populates="members")


# ─────────────────────────── reporting / SLA ───────────────────────────


class TicketCalendar(TenantScoped, Base):
    """Calendario laboral para el reloj de SLA.

    ``schedule``: {"dias": {"0": [{"desde":"09:00","hasta":"18:00"}], … "6": []},
                   "festivos": ["2026-12-25", …]}
    Los días son weekday() de Python (0=lunes). Un día sin tramos o festivo no computa.
    """

    __tablename__ = "ticket_calendars"

    id = Column(GUID(), primary_key=True, default=_uuid)
    name = Column(Unicode(120), nullable=False)
    timezone = Column(String(60), nullable=False, default="Europe/Madrid")
    schedule = Column(PortableJSON, nullable=False, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    policies = relationship("TicketSlaPolicy", back_populates="calendar")


class TicketSlaPolicy(TenantScoped, Base):
    """Objetivo de SLA: aplica al ticket del proyecto (o de empresa si ``project_id`` es NULL)
    que case con prioridad (+ servicio/cliente si se fijan). La más específica gana.

    ``response_min`` / ``resolution_min``: minutos laborales según ``calendar``.
    ``warn_pct`` / ``escalate_pct``: umbrales de aviso y escalado sobre el objetivo.
    """

    __tablename__ = "ticket_sla_policies"

    id = Column(GUID(), primary_key=True, default=_uuid)
    project_id = Column(GUID(), ForeignKey("ticket_projects.id", ondelete="CASCADE"), nullable=True, index=True)
    priority = Column(String(12), nullable=False, index=True)      # baja · normal · alta · critica
    service = Column(Unicode(120), nullable=True)
    client = Column(Unicode(120), nullable=True)
    calendar_id = Column(GUID(), ForeignKey("ticket_calendars.id", ondelete="SET NULL"), nullable=True)
    response_min = Column(Integer, nullable=True)                  # NULL = sin SLA de respuesta
    resolution_min = Column(Integer, nullable=True)
    warn_pct = Column(Integer, nullable=False, default=75)
    escalate_pct = Column(Integer, nullable=False, default=90)
    active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    calendar = relationship("TicketCalendar", back_populates="policies")
    project = relationship("TicketProject")


class TicketLink(TenantScoped, Base):
    """Relación entre tickets: duplica · relacionada · causa_raiz (problema) ·
    recurrencia (nuevo ticket tras la ventana de reapertura) · cambio · padre."""

    __tablename__ = "ticket_links"
    __table_args__ = (UniqueConstraint("tenant_id", "from_id", "to_id", "kind", name="uq_ticket_links_rel"),)

    id = Column(GUID(), primary_key=True, default=_uuid)
    from_id = Column(GUID(), ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    to_id = Column(GUID(), ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    kind = Column(String(16), nullable=False, default="relacionada")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class TicketTimeEntry(TenantScoped, Base):
    """Imputación de esfuerzo: minutos trabajados por persona o agente, con centro de coste."""

    __tablename__ = "ticket_time_entries"

    id = Column(GUID(), primary_key=True, default=_uuid)
    ticket_id = Column(GUID(), ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="SET NULL"), nullable=True)
    actor_label = Column(Unicode(200), nullable=False, default="")
    minutes = Column(Integer, nullable=False)
    note = Column(UnicodeText, nullable=True)
    cost_center = Column(Unicode(60), nullable=True)               # si difiere del del ticket
    spent_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
