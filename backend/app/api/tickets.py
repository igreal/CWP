"""Tickets: API de la consola — proyectos, tickets, sprints, automatismos,
adjuntos, calendarios y políticas SLA, métricas, informes y exportación."""
from __future__ import annotations

import csv
import io
import os
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile, File
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.dependencies import get_current_user, require_page_edit, require_page_view
from app.models.ticket import (
    AUTOMATION_ACTIONS, AUTOMATION_TRIGGERS, LINK_KINDS, TICKET_PRIORITIES,
    TICKET_TYPES, TicketAttachment, TicketCalendar, TicketSlaPolicy, TicketSprint,
)
from app.services import ticket_metrics as TM
from app.services import ticket_service as TS
from app.services.local_file_store import LocalFileStore
from app.utils.rate_limit_helpers import apply_rate_limit, apply_rate_limit_sync

router = APIRouter()

VIEW = "tickets"
MAX_ATTACHMENT_BYTES = 20 * 1024 * 1024


def _err(exc: Exception) -> HTTPException:
    return HTTPException(status_code=400, detail=str(exc))


def _ticket_or_404(db: Session, ref: str):
    try:
        return TS.get_ticket(db, ref)
    except TS.TicketError:
        raise HTTPException(status_code=404, detail="Ticket no encontrado")


def _project_or_404(db: Session, ref: str):
    try:
        return TS.get_project(db, ref)
    except TS.TicketError:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")


def _store() -> LocalFileStore:
    return LocalFileStore(settings.LOCAL_STORAGE_ROOT, "tickets")


# ─────────────────────────── catálogo ───────────────────────────


@router.get("/meta")
def meta(user=Depends(require_page_view(VIEW))):
    return {
        "tipos": list(TICKET_TYPES), "prioridades": list(TICKET_PRIORITIES),
        "triggers": list(AUTOMATION_TRIGGERS), "acciones": list(AUTOMATION_ACTIONS),
    }


@router.get("/destinos")
def destinations(db: Session = Depends(get_db), user=Depends(require_page_view(VIEW))):
    return {"destinos": TS.directory(db)}


# ─────────────────────────── proyectos ───────────────────────────


@router.get("/proyectos")
def list_projects(db: Session = Depends(get_db), user=Depends(require_page_view(VIEW))):
    return {"proyectos": [TS.project_out(db, p) for p in
                          db.query(TS.TicketProject).order_by(TS.TicketProject.name).all()]}


class ProjectIn(BaseModel):
    clave: str = Field(min_length=2, max_length=16)
    nombre: str = Field(min_length=2, max_length=200)
    descripcion: Optional[str] = Field(default=None, max_length=4000)
    workflow: Optional[dict] = None
    catalogos: Optional[dict] = None
    ventana_reapertura_dias: Optional[int] = Field(default=None, ge=0, le=365)


@router.post("/proyectos", status_code=201)
def create_project(data: ProjectIn, db: Session = Depends(get_db), user=Depends(require_page_edit(VIEW))):
    try:
        p = TS.create_project(db, key=data.clave, name=data.nombre, description=data.descripcion,
                              lead_user_id=str(user.id), workflow=data.workflow)
        if data.catalogos is not None:
            p.catalogs = data.catalogos
        if data.ventana_reapertura_dias is not None:
            p.reopen_window_days = data.ventana_reapertura_dias
        db.commit()
        return TS.project_out(db, p)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


@router.get("/proyectos/{ref}")
def get_project(ref: str, db: Session = Depends(get_db), user=Depends(require_page_view(VIEW))):
    return TS.project_out(db, _project_or_404(db, ref))


class ProjectPatch(BaseModel):
    nombre: Optional[str] = Field(default=None, max_length=200)
    descripcion: Optional[str] = Field(default=None, max_length=4000)
    workflow: Optional[dict] = None
    catalogos: Optional[dict] = None
    ventana_reapertura_dias: Optional[int] = Field(default=None, ge=0, le=365)
    calendario_defecto: Optional[str] = None
    activo: Optional[bool] = None


@router.patch("/proyectos/{ref}")
def update_project(ref: str, data: ProjectPatch, db: Session = Depends(get_db),
                   user=Depends(require_page_edit(VIEW))):
    p = _project_or_404(db, ref)
    try:
        if data.nombre is not None:
            p.name = data.nombre
        if data.descripcion is not None:
            p.description = data.descripcion
        if data.workflow is not None:
            TS.validate_workflow(data.workflow)
            p.workflow = data.workflow
        if data.catalogos is not None:
            p.catalogs = data.catalogos
        if data.ventana_reapertura_dias is not None:
            p.reopen_window_days = data.ventana_reapertura_dias
        if data.calendario_defecto is not None:
            cal = TS.by_pk(db, TicketCalendar, data.calendario_defecto)
            if data.calendario_defecto and cal is None:
                raise TS.TicketError("Calendario no encontrado")
            p.default_calendar_id = cal.id if cal else None
        if data.activo is not None:
            p.active = data.activo
        db.commit()
        return TS.project_out(db, p)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


# ─────────────────────────── tablero ───────────────────────────


@router.get("/tablero/{proyecto}")
def board(proyecto: str, db: Session = Depends(get_db), user=Depends(require_page_view(VIEW))):
    p = _project_or_404(db, proyecto)
    active = db.query(TicketSprint).filter(
        TicketSprint.project_id == p.id, TicketSprint.status == "activo").first()
    return {"proyecto": TS.project_out(db, p), "sprint_activo": TS.sprint_out(active) if active else None,
            "columnas": TS.board_columns(db, p)}


# ─────────────────────────── tickets ───────────────────────────


@router.get("")
def list_tickets(proyecto: Optional[str] = None,
                 scope: str = Query("abiertos", pattern="^(abiertos|cerrados|todos)$"),
                 sprint: Optional[str] = None, estado: Optional[str] = None,
                 texto: Optional[str] = None, mios: bool = False,
                 limite: int = Query(300, ge=1, le=1000),
                 db: Session = Depends(get_db), user=Depends(require_page_view(VIEW))):
    try:
        project = TS.get_project(db, proyecto) if proyecto else None
        tickets = TS.list_tickets(db, project=project, scope=scope, sprint=sprint,
                                  status=estado, text=texto,
                                  assignee_user_id=str(user.id) if mios else None,
                                  limit=limite)
        ctx = TS._out_context(db, tickets)
        return {"tickets": [TS.ticket_out(db, t, ctx=ctx) for t in tickets]}
    except TS.TicketError as exc:
        raise _err(exc)


# ─────────────────────────── calendarios y políticas de SLA ───────────────────────────
# Definidas antes de /{ticket_id}: las rutas de un segmento prevalecen en orden.


def _calendar_out(c: TicketCalendar) -> dict:
    return {"id": str(c.id), "nombre": c.name, "zona": c.timezone,
            "horario": c.schedule, "creado": c.created_at.isoformat() + "Z"}


def _policy_out(p: TicketSlaPolicy) -> dict:
    cal = p.calendar
    return {
        "id": str(p.id), "proyecto": p.project.key if p.project else None,
        "proyecto_id": str(p.project_id) if p.project_id else None,
        "prioridad": p.priority, "servicio": p.service, "cliente": p.client,
        "calendario_id": str(p.calendar_id) if p.calendar_id else None,
        "calendario": cal.name if cal else None,
        "respuesta_min": p.response_min, "resolucion_min": p.resolution_min,
        "aviso_pct": p.warn_pct, "escalado_pct": p.escalate_pct, "activa": p.active,
        "creada": p.created_at.isoformat() + "Z",
    }


@router.get("/calendarios")
def list_calendars(db: Session = Depends(get_db), user=Depends(require_page_view(VIEW))):
    return {"calendarios": [_calendar_out(c) for c in
                            db.query(TicketCalendar).order_by(TicketCalendar.name).all()]}


class CalendarIn(BaseModel):
    nombre: str = Field(min_length=2, max_length=120)
    zona: str = Field(default="Europe/Madrid", max_length=64)
    horario: Optional[dict] = None  # {"lunes":[["09:00","14:00"],...], "festivos":["2026-01-01"]}


@router.post("/calendarios", status_code=201)
def create_calendar(data: CalendarIn, db: Session = Depends(get_db),
                    user=Depends(require_page_edit(VIEW))):
    try:
        c = TS.create_calendar(db, name=data.nombre, timezone=data.zona, schedule=data.horario)
        db.commit()
        return _calendar_out(c)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


@router.delete("/calendarios/{calendar_id}", status_code=204)
def delete_calendar(calendar_id: str, db: Session = Depends(get_db),
                    user=Depends(require_page_edit(VIEW))):
    c = TS.by_pk(db, TicketCalendar, calendar_id)
    if c is None:
        raise HTTPException(status_code=404, detail="Calendario no encontrado")
    db.delete(c)
    db.commit()


@router.get("/politicas-sla")
def list_policies(proyecto: Optional[str] = None, db: Session = Depends(get_db),
                  user=Depends(require_page_view(VIEW))):
    q = db.query(TicketSlaPolicy).order_by(TicketSlaPolicy.priority)
    if proyecto:
        q = q.filter(TicketSlaPolicy.project_id == _project_or_404(db, proyecto).id)
    return {"politicas": [_policy_out(p) for p in q.all()]}


class PolicyIn(BaseModel):
    prioridad: str
    proyecto: Optional[str] = None           # vacío = política global
    servicio: Optional[str] = None
    cliente: Optional[str] = None
    calendario_id: Optional[str] = None
    respuesta_min: Optional[int] = Field(default=None, ge=1)
    resolucion_min: Optional[int] = Field(default=None, ge=1)
    aviso_pct: int = Field(default=75, ge=1, le=99)
    escalado_pct: int = Field(default=90, ge=1, le=100)


@router.post("/politicas-sla", status_code=201)
def create_policy(data: PolicyIn, db: Session = Depends(get_db),
                  user=Depends(require_page_edit(VIEW))):
    try:
        project = TS.get_project(db, data.proyecto) if data.proyecto else None
        p = TS.create_policy(db, priority=data.prioridad, response_min=data.respuesta_min,
                             resolution_min=data.resolucion_min, project=project,
                             service=data.servicio, client=data.cliente,
                             calendar_id=data.calendario_id, warn_pct=data.aviso_pct,
                             escalate_pct=data.escalado_pct)
        db.commit()
        return _policy_out(p)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


@router.patch("/politicas-sla/{policy_id}")
def update_policy(policy_id: str, data: dict, db: Session = Depends(get_db),
                  user=Depends(require_page_edit(VIEW))):
    p = TS.by_pk(db, TicketSlaPolicy, policy_id)
    if p is None:
        raise HTTPException(status_code=404, detail="Política no encontrada")
    TS.update_policy(db, p, data)
    db.commit()
    return _policy_out(p)


@router.delete("/politicas-sla/{policy_id}", status_code=204)
def delete_policy(policy_id: str, db: Session = Depends(get_db),
                  user=Depends(require_page_edit(VIEW))):
    p = TS.by_pk(db, TicketSlaPolicy, policy_id)
    if p is None:
        raise HTTPException(status_code=404, detail="Política no encontrada")
    db.delete(p)
    db.commit()


# ─────────────────────────── métricas e informes ───────────────────────────


@router.get("/metricas/resumen")
def metrics_summary(proyecto: Optional[str] = None, desde: Optional[str] = None,
                    hasta: Optional[str] = None, db: Session = Depends(get_db),
                    user=Depends(require_page_view(VIEW))):
    project = _project_or_404(db, proyecto) if proyecto else None
    return TM.summary(db, project=project, desde=TM._parse_date(desde), hasta=TM._parse_date(hasta, end=True))


@router.get("/metricas/flujo")
def metrics_flow(proyecto: Optional[str] = None, desde: Optional[str] = None,
                 hasta: Optional[str] = None, granularidad: str = Query("dia", pattern="^(dia|semana)$"),
                 db: Session = Depends(get_db), user=Depends(require_page_view(VIEW))):
    project = _project_or_404(db, proyecto) if proyecto else None
    return TM.flow(db, project=project, desde=TM._parse_date(desde),
                   hasta=TM._parse_date(hasta, end=True), grain=granularidad)


@router.get("/metricas/backlog")
def metrics_aging(proyecto: Optional[str] = None, dias_sin_tocar: int = Query(7, ge=1, le=90),
                  db: Session = Depends(get_db), user=Depends(require_page_view(VIEW))):
    project = _project_or_404(db, proyecto) if proyecto else None
    return TM.aging(db, project=project, stale_days=dias_sin_tocar)


@router.get("/metricas/calidad")
def metrics_quality(proyecto: Optional[str] = None, db: Session = Depends(get_db),
                    user=Depends(require_page_view(VIEW))):
    project = _project_or_404(db, proyecto) if proyecto else None
    return TM.quality(db, project=project)


@router.get("/metricas/productividad")
def metrics_productivity(proyecto: Optional[str] = None, desde: Optional[str] = None,
                         hasta: Optional[str] = None, db: Session = Depends(get_db),
                         user=Depends(require_page_view(VIEW))):
    project = _project_or_404(db, proyecto) if proyecto else None
    return TM.productivity(db, project=project, desde=TM._parse_date(desde),
                           hasta=TM._parse_date(hasta, end=True))


@router.get("/metricas/mapa")
def metrics_mapa(proyecto: Optional[str] = None, desde: Optional[str] = None,
                 hasta: Optional[str] = None, db: Session = Depends(get_db),
                 user=Depends(require_page_view(VIEW))):
    project = _project_or_404(db, proyecto) if proyecto else None
    return TM.mapa(db, project=project, desde=TM._parse_date(desde),
                   hasta=TM._parse_date(hasta, end=True))


@router.get("/metricas/estados/{ticket_ref}")
def metrics_state_times(ticket_ref: str, db: Session = Depends(get_db),
                        user=Depends(require_page_view(VIEW))):
    from datetime import timezone
    t = _ticket_or_404(db, ticket_ref)
    return TM.ticket_state_times(t, datetime.now(timezone.utc))


@router.get("/metricas/definiciones")
def metric_definitions(user=Depends(require_page_view(VIEW))):
    """Definiciones versionadas de cada métrica: la cifra es reproducible."""
    return {"version": 1, "metricas": TM.DEFINITIONS}


# ─────────────────────────── exportación (dato crudo para BI) ───────────────────────────


def _csv_safe(v: Any) -> Any:
    """Neutraliza la inyección de fórmulas al abrir el CSV en Excel/Sheets."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


def _csv(rows: list[dict], name: str) -> StreamingResponse:
    buf = io.StringIO()
    if rows:
        w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows({k: _csv_safe(v) for k, v in r.items()} for r in rows)
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/export/tickets.csv")
def export_tickets_csv(request: Request, proyecto: Optional[str] = None, desde: Optional[str] = None,
                       hasta: Optional[str] = None, db: Session = Depends(get_db),
                       user=Depends(require_page_view(VIEW))):
    apply_rate_limit_sync(request, "10/minute", lambda: f"export:{user.id}",
                          "Demasiadas exportaciones. Intenta más tarde.")
    project = _project_or_404(db, proyecto) if proyecto else None
    return _csv(TM.raw_tickets(db, project=project, desde=TM._parse_date(desde),
                               hasta=TM._parse_date(hasta, end=True)), "tickets.csv")


@router.get("/export/eventos.csv")
def export_events_csv(request: Request, proyecto: Optional[str] = None, desde: Optional[str] = None,
                      hasta: Optional[str] = None, db: Session = Depends(get_db),
                      user=Depends(require_page_view(VIEW))):
    apply_rate_limit_sync(request, "10/minute", lambda: f"export:{user.id}",
                          "Demasiadas exportaciones. Intenta más tarde.")
    project = _project_or_404(db, proyecto) if proyecto else None
    return _csv(TM.raw_events(db, project=project, desde=TM._parse_date(desde),
                              hasta=TM._parse_date(hasta, end=True)), "ticket_eventos.csv")


@router.get("/export/crudo")
def export_raw(request: Request, proyecto: Optional[str] = None, desde: Optional[str] = None,
               hasta: Optional[str] = None, db: Session = Depends(get_db),
               user=Depends(require_page_view(VIEW))):
    """Dato crudo JSON (tickets + event log) para Power BI / Tableau / OData."""
    apply_rate_limit_sync(request, "10/minute", lambda: f"export:{user.id}",
                          "Demasiadas exportaciones. Intenta más tarde.")
    project = _project_or_404(db, proyecto) if proyecto else None
    return {"tickets": TM.raw_tickets(db, project=project, desde=TM._parse_date(desde),
                                      hasta=TM._parse_date(hasta, end=True)),
            "eventos": TM.raw_events(db, project=project, desde=TM._parse_date(desde),
                                     hasta=TM._parse_date(hasta, end=True))}


class LinkIn(BaseModel):
    destino: str = Field(min_length=1, max_length=40)
    tipo: str = "relacionada"


class TicketIn(BaseModel):
    proyecto: str = Field(min_length=2, max_length=16)
    titulo: str = Field(min_length=3, max_length=300)
    descripcion: Optional[str] = Field(default=None, max_length=20000)
    tipo: str = "tarea"
    prioridad: str = "normal"
    asignado: Optional[str] = Field(default=None, max_length=200)
    puntos: Optional[float] = None
    etiquetas: Optional[list[str]] = None
    plazo: Optional[datetime] = None
    sprint_id: Optional[str] = None
    epica: Optional[str] = None
    padre: Optional[str] = None
    vinculos: Optional[list[LinkIn]] = None
    # campos estructurados y dimensiones de corte
    categoria: Optional[str] = None
    subcategoria: Optional[str] = None
    servicio: Optional[str] = None
    canal: Optional[str] = None
    impacto: Optional[str] = None
    urgencia: Optional[str] = None
    cliente: Optional[str] = None
    proveedor: Optional[str] = None
    ubicacion: Optional[str] = None
    centro_coste: Optional[str] = None
    zona_solicitante: Optional[str] = None


@router.post("", status_code=201)
def create_ticket(data: TicketIn, db: Session = Depends(get_db), user=Depends(require_page_edit(VIEW))):
    try:
        project = TS.get_project(db, data.proyecto)
        epic_id = TS.get_ticket(db, data.epica).id if data.epica else None
        t = TS.create_ticket(
            db, project=project, title=data.titulo, description=data.descripcion,
            type=data.tipo, priority=data.prioridad, assignee=data.asignado,
            reporter_user=user, sprint_id=data.sprint_id, epic_id=epic_id,
            points=data.puntos, labels=data.etiquetas, due_at=data.plazo,
            parent_id=data.padre,
            links=[l.model_dump() for l in data.vinculos] if data.vinculos else None,
            category=data.categoria, subcategory=data.subcategoria,
            service=data.servicio, channel=data.canal, impact=data.impacto,
            urgency=data.urgencia, client=data.cliente, provider=data.proveedor,
            location=data.ubicacion, cost_center=data.centro_coste,
            requester_tz=data.zona_solicitante,
        )
        db.commit()
        return TS.ticket_out(db, t, full=True)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


@router.get("/{ticket_id}")
def get_ticket(ticket_id: str, db: Session = Depends(get_db), user=Depends(require_page_view(VIEW))):
    return TS.ticket_out(db, _ticket_or_404(db, ticket_id), full=True)


class TicketPatch(BaseModel):
    titulo: Optional[str] = Field(default=None, min_length=3, max_length=300)
    descripcion: Optional[str] = Field(default=None, max_length=20000)
    tipo: Optional[str] = None
    prioridad: Optional[str] = None
    puntos: Optional[float] = None
    etiquetas: Optional[list[str]] = None
    plazo: Optional[datetime] = None
    sprint_id: Optional[str] = None
    categoria: Optional[str] = None
    subcategoria: Optional[str] = None
    servicio: Optional[str] = None
    canal: Optional[str] = None
    impacto: Optional[str] = None
    urgencia: Optional[str] = None
    causa_raiz: Optional[str] = None
    codigo_resolucion: Optional[str] = None
    cliente: Optional[str] = None
    proveedor: Optional[str] = None
    ubicacion: Optional[str] = None
    centro_coste: Optional[str] = None


@router.patch("/{ticket_id}")
def update_ticket(ticket_id: str, data: TicketPatch, db: Session = Depends(get_db),
                  user=Depends(require_page_edit(VIEW))):
    t = _ticket_or_404(db, ticket_id)
    try:
        TS.update_ticket(db, t, actor_label=user.display_name,
                         **{k: v for k, v in data.model_dump(exclude_unset=True).items()
                            if k != "sprint_id"})
        if data.sprint_id is not None or "sprint_id" in data.model_fields_set:
            TS.move_to_sprint(db, t, data.sprint_id, actor_label=user.display_name)
        db.commit()
        return TS.ticket_out(db, t, full=True)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


class TransitionIn(BaseModel):
    estado: str = Field(min_length=2, max_length=32)
    nota: Optional[str] = Field(default=None, max_length=1000)
    resolucion: Optional[str] = None          # código de resolución (obligatorio al resolver)
    causa: Optional[str] = None               # causa raíz catalogada
    motivo: Optional[str] = None              # motivo de reapertura (obligatorio al reabrir)
    modo: Optional[str] = None                # continuar | reiniciar (reloj de resolución)


@router.post("/{ticket_id}/transicion")
def transition_ticket(ticket_id: str, data: TransitionIn, db: Session = Depends(get_db),
                      user=Depends(require_page_edit(VIEW))):
    t = _ticket_or_404(db, ticket_id)
    try:
        TS.transition(db, t, data.estado, actor_label=user.display_name, note=data.nota,
                      resolucion=data.resolucion, causa=data.causa,
                      motivo=data.motivo, reopen_mode=data.modo or "continuar")
        db.commit()
        return TS.ticket_out(db, t, full=True)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


class AssignIn(BaseModel):
    destino: Optional[str] = Field(default=None, max_length=200)


@router.post("/{ticket_id}/asignar")
def assign_ticket(ticket_id: str, data: AssignIn, db: Session = Depends(get_db),
                  user=Depends(require_page_edit(VIEW))):
    t = _ticket_or_404(db, ticket_id)
    try:
        TS.assign(db, t, data.destino, actor_label=user.display_name)
        db.commit()
        return TS.ticket_out(db, t, full=True)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


class CommentIn(BaseModel):
    texto: str = Field(min_length=1, max_length=10000)
    interna: bool = False                     # nota interna: no cuenta como primera respuesta


@router.post("/{ticket_id}/comentarios", status_code=201)
def comment_ticket(ticket_id: str, data: CommentIn, db: Session = Depends(get_db),
                   user=Depends(require_page_edit(VIEW))):
    t = _ticket_or_404(db, ticket_id)
    try:
        TS.comment(db, t, data.texto, author_label=user.display_name, author_user=user,
                   internal=data.interna)
        db.commit()
        return TS.ticket_out(db, t, full=True)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


class WatchIn(BaseModel):
    ref: str = Field(min_length=1, max_length=200)
    accion: str = Field(default="seguir", pattern="^(seguir|dejar)$")


@router.post("/{ticket_id}/vigilancia")
def watch_ticket(ticket_id: str, data: WatchIn, db: Session = Depends(get_db),
                 user=Depends(require_page_edit(VIEW))):
    t = _ticket_or_404(db, ticket_id)
    watchers = [w for w in (t.watchers or []) if isinstance(w, dict)]
    watchers = [w for w in watchers if w.get("ref") != data.ref]
    if data.accion == "seguir":
        try:
            u = TS.user_by_ref(db, data.ref)
        except TS.TicketError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        watchers.append({"tipo": "usuario", "ref": str(u.id)})
    t.watchers = watchers
    db.commit()
    return {"watchers": t.watchers}


# ─────────────────────────── sprints ───────────────────────────


class SprintIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)
    objetivo: Optional[str] = Field(default=None, max_length=2000)
    inicio: Optional[datetime] = None
    fin: Optional[datetime] = None


@router.post("/proyectos/{ref}/sprints", status_code=201)
def create_sprint(ref: str, data: SprintIn, db: Session = Depends(get_db),
                  user=Depends(require_page_edit(VIEW))):
    p = _project_or_404(db, ref)
    try:
        sp = TS.create_sprint(db, project=p, name=data.nombre, goal=data.objetivo,
                              starts_at=data.inicio, ends_at=data.fin)
        db.commit()
        return TS.sprint_out(sp)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


@router.post("/sprints/{sprint_id}/activar")
def start_sprint(sprint_id: str, db: Session = Depends(get_db), user=Depends(require_page_edit(VIEW))):
    sp = TS.by_pk(db, TicketSprint, sprint_id)
    if sp is None:
        raise HTTPException(status_code=404, detail="Sprint no encontrado")
    try:
        TS.start_sprint(db, sp)
        db.commit()
        return TS.sprint_out(sp)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


@router.post("/sprints/{sprint_id}/cerrar")
def close_sprint(sprint_id: str, db: Session = Depends(get_db), user=Depends(require_page_edit(VIEW))):
    sp = TS.by_pk(db, TicketSprint, sprint_id)
    if sp is None:
        raise HTTPException(status_code=404, detail="Sprint no encontrado")
    try:
        TS.close_sprint(db, sp, actor_label=user.display_name)
        db.commit()
        return TS.sprint_out(sp)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


# ─────────────────────────── automatismos ───────────────────────────


class AutomationIn(BaseModel):
    nombre: str = Field(min_length=2, max_length=200)
    trigger: str
    condiciones: list = []
    acciones: list = []
    match: str = "todas"
    cada_min: int | None = None


@router.post("/proyectos/{ref}/automatismos", status_code=201)
def create_automation(ref: str, data: AutomationIn, db: Session = Depends(get_db),
                      user=Depends(require_page_edit(VIEW))):
    p = _project_or_404(db, ref)
    try:
        r = TS.create_automation(db, project=p, name=data.nombre, trigger=data.trigger,
                                 conditions=data.condiciones, actions=data.acciones,
                                 match=data.match, schedule_min=data.cada_min)
        db.commit()
        return TS.automation_out(r)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


@router.patch("/automatismos/{rule_id}")
def update_automation(rule_id: str, data: AutomationIn, db: Session = Depends(get_db),
                      user=Depends(require_page_edit(VIEW))):
    r = TS.by_pk(db, TS.TicketAutomation, rule_id)
    if r is None:
        raise HTTPException(status_code=404, detail="Regla no encontrada")
    try:
        TS.validate_automation_spec(trigger=data.trigger, actions=data.acciones,
                                    match=data.match, schedule_min=data.cada_min)
        r.name, r.trigger = data.nombre, data.trigger
        r.conditions, r.actions = data.condiciones, data.acciones
        r.match, r.schedule_min = data.match, data.cada_min
        db.commit()
        return TS.automation_out(r)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


@router.post("/automatismos/{rule_id}/toggle")
def toggle_automation(rule_id: str, db: Session = Depends(get_db),
                      user=Depends(require_page_edit(VIEW))):
    r = TS.by_pk(db, TS.TicketAutomation, rule_id)
    if r is None:
        raise HTTPException(status_code=404, detail="Regla no encontrada")
    r.enabled = not r.enabled
    db.commit()
    return TS.automation_out(r)


@router.delete("/automatismos/{rule_id}", status_code=204)
def delete_automation(rule_id: str, db: Session = Depends(get_db),
                      user=Depends(require_page_edit(VIEW))):
    r = TS.by_pk(db, TS.TicketAutomation, rule_id)
    if r is None:
        raise HTTPException(status_code=404, detail="Regla no encontrada")
    db.delete(r)
    db.commit()


# ─────────────────────────── colas (queues JSM) ───────────────────────────


class QueueIn(BaseModel):
    nombre: str = Field(min_length=2, max_length=120)
    filtros: dict = {}
    orden: int = 0


@router.get("/proyectos/{ref}/colas")
def list_queues(ref: str, db: Session = Depends(get_db),
                user=Depends(require_page_view(VIEW))):
    project = _project_or_404(db, ref)
    created = TS.ensure_default_queues(db, project)  # proyectos pre-colas (legacy)
    if created:
        db.commit()
    return TS.list_queues(db, project)


@router.post("/proyectos/{ref}/colas", status_code=201)
def create_queue(ref: str, data: QueueIn, db: Session = Depends(get_db),
                 user=Depends(require_page_edit(VIEW))):
    try:
        q = TS.save_queue(db, project=_project_or_404(db, ref), name=data.nombre,
                          filters=data.filtros, sort_order=data.orden)
        db.commit()
        return TS.queue_out(q)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


@router.patch("/colas/{queue_id}")
def update_queue(queue_id: str, data: QueueIn, db: Session = Depends(get_db),
                 user=Depends(require_page_edit(VIEW))):
    q = TS.by_pk(db, TS.TicketQueue, queue_id)
    if q is None:
        raise HTTPException(status_code=404, detail="Cola no encontrada")
    try:
        TS.save_queue(db, project=q.project, name=data.nombre,
                      filters=data.filtros, queue_id=queue_id, sort_order=data.orden)
        db.commit()
        return TS.queue_out(q)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


@router.delete("/colas/{queue_id}", status_code=204)
def delete_queue(queue_id: str, db: Session = Depends(get_db),
                 user=Depends(require_page_edit(VIEW))):
    q = TS.by_pk(db, TS.TicketQueue, queue_id)
    if q is None:
        raise HTTPException(status_code=404, detail="Cola no encontrada")
    db.delete(q)
    db.commit()


@router.get("/colas/{queue_id}/tickets")
def queue_tickets(request: Request, queue_id: str, db: Session = Depends(get_db),
                  user=Depends(require_page_view(VIEW))):
    apply_rate_limit_sync(request, "60/minute", lambda: f"cola:{user.id}",
                          "Demasiadas evaluaciones de cola. Intenta más tarde.")
    q = TS.by_pk(db, TS.TicketQueue, queue_id)
    if q is None:
        raise HTTPException(status_code=404, detail="Cola no encontrada")
    tickets = TS.queue_tickets(db, q)
    ctx = TS._out_context(db, tickets)
    return {"cola": TS.queue_out(q), "total": len(tickets),
            "items": [TS.ticket_out(db, t, ctx=ctx) for t in tickets]}


# ─────────────────────────── equipos de asignación ───────────────────────────


class GroupIn(BaseModel):
    nombre: str = Field(min_length=2, max_length=120)
    estrategia: str = "round_robin"
    miembros: list = []          # [{tipo: usuario|agente, ref, nombre?, skills?, max_abiertos?}]


@router.get("/proyectos/{ref}/equipos")
def list_groups(ref: str, db: Session = Depends(get_db),
                user=Depends(require_page_view(VIEW))):
    return TS.list_groups(db, _project_or_404(db, ref))


@router.post("/proyectos/{ref}/equipos", status_code=201)
def create_group(ref: str, data: GroupIn, db: Session = Depends(get_db),
                 user=Depends(require_page_edit(VIEW))):
    try:
        g = TS.save_group(db, project=_project_or_404(db, ref), name=data.nombre,
                          strategy=data.estrategia, members=data.miembros)
        db.commit()
        return TS.group_out(g)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


@router.patch("/equipos/{group_id}")
def update_group(group_id: str, data: GroupIn, db: Session = Depends(get_db),
                 user=Depends(require_page_edit(VIEW))):
    g = TS.by_pk(db, TS.TicketGroup, group_id)
    if g is None:
        raise HTTPException(status_code=404, detail="Equipo no encontrado")
    try:
        g = TS.save_group(db, project=g.project, name=data.nombre,
                          strategy=data.estrategia, members=data.miembros, group_id=group_id)
        db.commit()
        return TS.group_out(g)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


@router.delete("/equipos/{group_id}", status_code=204)
def delete_group(group_id: str, db: Session = Depends(get_db),
                 user=Depends(require_page_edit(VIEW))):
    g = TS.by_pk(db, TS.TicketGroup, group_id)
    if g is None:
        raise HTTPException(status_code=404, detail="Equipo no encontrado")
    db.delete(g)
    db.commit()


# ─────────────────────────── adjuntos ───────────────────────────


@router.post("/{ticket_id}/adjuntos", status_code=201)
async def upload_attachment(request: Request, ticket_id: str, fichero: UploadFile = File(...),
                            db: Session = Depends(get_db), user=Depends(require_page_edit(VIEW))):
    await apply_rate_limit(request, "20/minute", lambda: f"adjunto:{user.id}",
                           "Demasiados adjuntos seguidos. Intenta más tarde.")
    t = _ticket_or_404(db, ticket_id)
    content = await fichero.read()
    if not content:
        raise HTTPException(status_code=400, detail="Fichero vacío")
    if len(content) > MAX_ATTACHMENT_BYTES:
        raise HTTPException(status_code=400, detail="Máximo 20 MB por adjunto")
    name = os.path.basename(fichero.filename or "adjunto")[:240] or "adjunto"
    ref = f"{t.id}/{os.urandom(4).hex()}-{name}"
    try:
        _store().save(ref, content)
    except Exception as exc:  # noqa: BLE001
        raise _err(exc)
    att = TicketAttachment(ticket_id=t.id, file_ref=ref, filename=name,
                           content_type=fichero.content_type, size_bytes=len(content),
                           uploaded_by_label=user.display_name)
    db.add(att)
    db.commit()
    return {"id": str(att.id), "nombre": att.filename, "bytes": att.size_bytes}


@router.get("/adjuntos/{attachment_id}/descargar")
def download_attachment(attachment_id: str, db: Session = Depends(get_db),
                        user=Depends(require_page_view(VIEW))):
    att = TS.by_pk(db, TicketAttachment, attachment_id)
    if att is None or db.get(TS.Ticket, att.ticket_id) is None:
        # El get del ticket aplica el scope de departamento: un adjunto de un
        # ticket de otro departamento responde 404 aunque se conozca su uuid.
        raise HTTPException(status_code=404, detail="Adjunto no encontrado")
    try:
        path = _store().resolve(att.file_ref)
    except Exception:
        raise HTTPException(status_code=404, detail="Fichero no disponible")
    # Tipos ejecutables se sirven como binario: aunque Content-Disposition es
    # attachment, un html/svg con su media_type invita al sniffing.
    ct = (att.content_type or "").split(";")[0].strip().lower()
    if ct in {"text/html", "image/svg+xml", "application/xhtml+xml",
              "text/javascript", "application/javascript", "text/xml"}:
        ct = "application/octet-stream"
    resp = FileResponse(path, filename=att.filename,
                        media_type=ct or "application/octet-stream")
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


# ─────────────────────────── vínculos, imputaciones y CSAT ───────────────────────────


@router.post("/{ticket_id}/vinculos", status_code=201)
def link_ticket(ticket_id: str, data: LinkIn, db: Session = Depends(get_db),
                user=Depends(require_page_edit(VIEW))):
    t = _ticket_or_404(db, ticket_id)
    try:
        TS.link_tickets(db, t, data.destino, data.tipo, actor_label=user.display_name)
        db.commit()
        return TS.ticket_out(db, t, full=True)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


@router.delete("/{ticket_id}/vinculos/{link_id}", status_code=204)
def unlink_ticket(ticket_id: str, link_id: str, db: Session = Depends(get_db),
                  user=Depends(require_page_edit(VIEW))):
    t = _ticket_or_404(db, ticket_id)
    try:
        TS.unlink_tickets(db, t, link_id, actor_label=user.display_name)
        db.commit()
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


class TimeEntryIn(BaseModel):
    minutos: int = Field(ge=1, le=100000)
    nota: Optional[str] = Field(default=None, max_length=2000)
    centro_coste: Optional[str] = Field(default=None, max_length=60)
    fecha: Optional[datetime] = None


@router.post("/{ticket_id}/imputaciones", status_code=201)
def add_imputacion(ticket_id: str, data: TimeEntryIn, db: Session = Depends(get_db),
                   user=Depends(require_page_edit(VIEW))):
    t = _ticket_or_404(db, ticket_id)
    try:
        e = TS.add_time_entry(db, t, minutes=data.minutos, note=data.nota,
                              cost_center=data.centro_coste, spent_at=data.fecha,
                              actor_label=user.display_name, actor_user=user)
        db.commit()
        return {"id": str(e.id), "minutos": e.minutes, "centro_coste": e.cost_center,
                "fecha": e.spent_at.isoformat() + "Z"}
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


@router.delete("/{ticket_id}/imputaciones/{entry_id}", status_code=204)
def delete_imputacion(ticket_id: str, entry_id: str, db: Session = Depends(get_db),
                      user=Depends(require_page_edit(VIEW))):
    t = _ticket_or_404(db, ticket_id)
    e = TS.by_pk(db, TS.TicketTimeEntry, entry_id)
    if e is None or str(e.ticket_id) != str(t.id):
        raise HTTPException(status_code=404, detail="Imputación no encontrada")
    db.delete(e)
    db.commit()


class CsatIn(BaseModel):
    puntuacion: int = Field(ge=1, le=5)
    comentario: Optional[str] = Field(default=None, max_length=2000)


@router.post("/{ticket_id}/csat")
def rate_ticket(ticket_id: str, data: CsatIn, db: Session = Depends(get_db),
                user=Depends(require_page_edit(VIEW))):
    t = _ticket_or_404(db, ticket_id)
    try:
        TS.rate_csat(db, t, score=data.puntuacion, comment_text=data.comentario,
                     actor_label=user.display_name)
        db.commit()
        return TS.ticket_out(db, t, full=True)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)


class RecurrenceIn(BaseModel):
    titulo: Optional[str] = Field(default=None, max_length=300)
    descripcion: Optional[str] = Field(default=None, max_length=20000)
    prioridad: Optional[str] = None


@router.post("/{ticket_id}/recurrencia", status_code=201)
def create_recurrence(ticket_id: str, data: RecurrenceIn | None = None,
                      db: Session = Depends(get_db), user=Depends(require_page_edit(VIEW))):
    """Fuera de ventana de reapertura: crea ticket nuevo vinculado como recurrencia
    (cuenta en el informe de calidad, no como reapertura del original)."""
    src = _ticket_or_404(db, ticket_id)
    try:
        t = TS.create_ticket(
            db, project=src.project,
            title=(data.titulo if data and data.titulo else f"[Recurrencia] {src.title}"),
            description=(data.descripcion if data else None) or src.description,
            type=src.type, priority=(data.prioridad if data else None) or src.priority,
            reporter_user=user, category=src.category, subcategory=src.subcategory,
            service=src.service, channel=src.channel, client=src.client,
            provider=src.provider, location=src.location, cost_center=src.cost_center,
        )
        TS.link_tickets(db, t, src.code, "recurrencia", actor_label=user.display_name)
        db.commit()
        return TS.ticket_out(db, t, full=True)
    except TS.TicketError as exc:
        db.rollback()
        raise _err(exc)
