"""Métricas e informes de tickets: se calculan a partir del historial de eventos
(`ticket_events`), inmutable — cada cifra es reproducible y auditable.

- Tiempos: FRT, hasta asignación, TTR (natural / laboral / sin pausas / último
  ciclo tras reapertura), cierre, y desglose por estado y por ticket.
- Calidad: reaperturas (tasa, nº, motivo), FCR, reasignaciones, escalados SLA.
- Demanda: flujo entrada/salida por periodo, backlog y antigüedad, sin asignar.
- SLA: cumplimiento % por reloj con cortes por prioridad/servicio/cliente/grupo.
- Esfuerzo, interacciones, CSAT e higiene del dato.

Todo se sirve vía ``/api/tickets/metricas/*`` y ``/api/tickets/export/*`` (CSV y
dato crudo JSON) — misma fuente que alimentaría un BI externo.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from statistics import median
from typing import Any, Iterable, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.ticket import (
    STATUS_GROUP_DONE,
    STATUS_GROUP_PAUSE,
    Ticket,
    TicketCalendar,
    TicketComment,
    TicketEvent,
    TicketProject,
    TicketTimeEntry,
)
from app.services import ticket_sla as sla
from app.services import ticket_service as ts

# Definiciones versionadas de cada métrica expuesta: la cifra es reproducible.
DEFINITIONS = {
    "frt": "creación → primera respuesta humana pública (notas internas y respuestas de agente no cuentan)",
    "tta": "creación → primera asignación a persona o agente",
    "ttr_natural": "creación → resolución, tiempo de calendario",
    "ttr_laboral": "creación → resolución en segundos laborables del calendario asignado",
    "ttr_sin_pausas": "TTR natural menos segundos en estados de pausa de SLA",
    "ttr_ultimo_ciclo": "última reapertura (o creación) → resolución",
    "t_cierre": "resolución → cierre (latencia de confirmación)",
    "tiempo_por_estado": "suma de intervalos por estado, reconstruida del event log",
    "tasa_reapertura": "tickets con ≥1 reapertura / tickets resueltos",
    "fcr": "resueltos con ≤1 asignación y ≤1 comentario público de persona",
    "reasignaciones": "eventos de asignación más allá de la primera, por ticket",
    "escalados_sla": "eventos sla_incumplido registrados",
    "aging": "vivos por tramo de antigüedad (0-2d, 3-7d, 8-30d, >30d) + sin asignar + sin actualización",
    "flujo": "creados vs resueltos por periodo (cohorte por fecha de creación)",
    "sla_cumplimiento": "evaluados con objetivo → cumplidos (hit antes de límite, no breached)",
    "esfuerzo": "suma de minutos imputados por actor y centro de coste",
    "interacciones": "media de comentarios públicos por ticket",
    "csat": "media 1-5 y tasa de respuesta sobre tickets cerrados",
}


def _aware(d):
    return sla._aware(d)


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    vals = sorted(values)
    k = (len(vals) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(vals) - 1)
    frac = k - lo
    return round(vals[lo] + (vals[hi] - vals[lo]) * frac, 1)


def _dist(values: Iterable[float], unit: float = 3600.0) -> dict[str, Any]:
    vals = [v / unit for v in values if v is not None]
    if not vals:
        return {"n": 0}
    return {
        "n": len(vals),
        "media": round(sum(vals) / len(vals), 2),
        "p50": percentile(vals, 0.50),
        "p90": percentile(vals, 0.90),
        "p95": percentile(vals, 0.95),
    }


def _scoped(db: Session, project: Optional[TicketProject], desde, hasta) -> list[Ticket]:
    q = db.query(Ticket).options(
        joinedload(Ticket.project),
        selectinload(Ticket.events),
        selectinload(Ticket.comments),
    )
    if project is not None:
        q = q.filter(Ticket.project_id == project.id)
    if desde:
        q = q.filter(Ticket.created_at >= desde.replace(tzinfo=None))
    if hasta:
        q = q.filter(Ticket.created_at <= hasta.replace(tzinfo=None))
    return q.all()


def _parse_date(v: str | None, end: bool = False) -> datetime | None:
    if not v:
        return None
    try:
        d = datetime.fromisoformat(str(v)[:10])
        if end:
            d += timedelta(days=1)
        from datetime import timezone
        return d.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


# ─────────────────── filas ligeras y agregados SQL (gran volumen) ───────────────────

_ROW_COLS = (
    Ticket.id, Ticket.project_id, Ticket.status, Ticket.priority, Ticket.service,
    Ticket.client, Ticket.category, Ticket.channel, Ticket.resolution_code,
    Ticket.created_at, Ticket.first_response_at, Ticket.first_assigned_at,
    Ticket.resolved_at, Ticket.closed_at, Ticket.pause_seconds, Ticket.reopened_count,
    Ticket.reopen_reason, Ticket.assignee_label, Ticket.csat_score,
    Ticket.assignee_agent_id, Ticket.assignee_user_id,
    Ticket.sla_response_target_min, Ticket.sla_resolution_target_min,
    Ticket.sla_response_breached, Ticket.sla_resolution_breached,
)
_ROW_KEYS = [c.key for c in _ROW_COLS]


def _scope_filters(q, project, desde, hasta):
    if project is not None:
        q = q.filter(Ticket.project_id == project.id)
    if desde:
        q = q.filter(Ticket.created_at >= desde.replace(tzinfo=None))
    if hasta:
        q = q.filter(Ticket.created_at <= hasta.replace(tzinfo=None))
    return q


def _scoped_rows(db: Session, project, desde, hasta) -> list[dict[str, Any]]:
    """Tickets como dicts de columnas — sin ORM ni relaciones: escala a >10k/año."""
    q = _scope_filters(db.query(*_ROW_COLS), project, desde, hasta)
    return [dict(zip(_ROW_KEYS, r)) for r in q.all()]


def _event_facts(db: Session, project, desde, hasta,
                 with_transitions: bool = True) -> dict[str, Any]:
    """Agregados del event log por ticket, calculados en SQL (una pasada)."""
    base = db.query(TicketEvent.ticket_id).join(Ticket, TicketEvent.ticket_id == Ticket.id)
    base = _scope_filters(base, project, desde, hasta)

    counts: dict[tuple[str, str], int] = {}
    for tid, kind, n in (base.with_entities(TicketEvent.ticket_id, TicketEvent.kind, func.count())
                       .group_by(TicketEvent.ticket_id, TicketEvent.kind).all()):
        counts[(str(tid), kind)] = n

    reopen_last: dict[str, datetime] = {}
    for tid, mx in (base.with_entities(TicketEvent.ticket_id, func.max(TicketEvent.created_at))
                    .filter(TicketEvent.kind == "reapertura")
                    .group_by(TicketEvent.ticket_id).all()):
        reopen_last[str(tid)] = mx

    reopen_origen = {
        str(k): v for k, v in
        base.with_entities(TicketEvent.actor_kind, func.count())
        .filter(TicketEvent.kind == "reapertura")
        .group_by(TicketEvent.actor_kind).all()}

    transitions: dict[str, list[tuple]] = defaultdict(list)
    if with_transitions:
        for tid, old, new, ts_, eid in (
                base.with_entities(TicketEvent.ticket_id, TicketEvent.old_value,
                                   TicketEvent.new_value, TicketEvent.created_at, TicketEvent.id)
                .filter(TicketEvent.kind == "transicion")
                .order_by(TicketEvent.ticket_id, TicketEvent.created_at, TicketEvent.id).all()):
            transitions[str(tid)].append((old, new, ts_, eid))

    # Reclasificaciones tardías: 'edicion' de category después de resolved_at.
    late_cat = (_scope_filters(
        db.query(func.count(func.distinct(TicketEvent.ticket_id)))
        .join(Ticket, TicketEvent.ticket_id == Ticket.id)
        .filter(TicketEvent.kind == "edicion", TicketEvent.field == "category",
                Ticket.resolved_at.isnot(None),
                TicketEvent.created_at > Ticket.resolved_at),
        project, desde, hasta).scalar()) or 0

    return {"counts": counts, "reopen_last": reopen_last, "late_cat": late_cat,
            "reopen_origen": reopen_origen, "transitions": transitions}


def _comment_facts(db: Session, project, desde, hasta) -> dict[str, tuple[int, int]]:
    """ticket_id → (comentarios públicos, públicos escritos por persona)."""
    q = (db.query(TicketComment.ticket_id,
                  func.count().filter(TicketComment.internal.is_(False)),
                  func.count().filter((TicketComment.internal.is_(False))
                                      & (TicketComment.author_user_id.isnot(None))))
         .join(Ticket, TicketComment.ticket_id == Ticket.id)
         .group_by(TicketComment.ticket_id))
    q = _scope_filters(q, project, desde, hasta)
    return {str(tid): (pub, per) for tid, pub, per in q.all()}


class _MetricsContext:
    """Resuelve grupo de estado, política SLA y calendario por fila usando catálogos
    cargados una sola vez (proyectos, políticas y calendarios son conjuntos pequeños)."""

    def __init__(self, db: Session):
        self.projects = {str(p.id): p for p in db.query(TicketProject).all()}
        self.groups = {pid: {s["id"]: (s.get("grupo") or "abierto")
                             for s in ts.workflow(p)["estados"]}
                       for pid, p in self.projects.items()}
        self.policies = sla._active_policies(db, {})
        self.calendars = {str(c.id): c for c in db.query(TicketCalendar).all()}

    def group(self, row) -> str:
        return self.groups.get(str(row["project_id"]), {}).get(
            row["status"], "abierto")

    def policy_for(self, row):
        best, best_score = None, -1
        for p in self.policies:
            if p.priority != row["priority"]:
                continue
            if p.project_id and str(p.project_id) != str(row["project_id"]):
                continue
            if p.service and p.service != (row["service"] or ""):
                continue
            if p.client and p.client != (row["client"] or ""):
                continue
            score = bool(p.project_id) + bool(p.service) + bool(p.client)
            if score > best_score:
                best, best_score = p, score
        return best

    def calendar_for(self, row):
        pol = self.policy_for(row)
        if pol and pol.calendar_id:
            return self.calendars.get(str(pol.calendar_id))
        proj = self.projects.get(str(row["project_id"]))
        if proj and proj.default_calendar_id:
            return self.calendars.get(str(proj.default_calendar_id))
        return None


# ─────────────────────────── desglose por estado (eventos) ───────────────────────────


def _state_intervals(ticket: Ticket, now: datetime) -> list[tuple[str, datetime, datetime]]:
    """[(estado, desde, hasta)] reconstruidos del event log ordenado."""
    events = sorted(
        [e for e in ticket.events if e.kind == "transicion"],
        key=lambda e: (e.created_at, str(e.id)),
    )
    bounds = []
    cur_status, cur_start = ticket.status, _aware(ticket.created_at)
    # El estado inicial no es el actual si hubo transiciones: reconstruye desde la 1ª.
    for e in events:
        bounds.append((e.old_value or cur_status, cur_start, _aware(e.created_at)))
        cur_status, cur_start = e.new_value or cur_status, _aware(e.created_at)
    bounds.append((cur_status, cur_start, now))
    return bounds


def per_state_seconds(tickets: list[Ticket], now: datetime) -> dict[str, float]:
    acc: dict[str, float] = defaultdict(float)
    for t in tickets:
        for status, a, b in _state_intervals(t, now):
            acc[status] += max(0.0, (b - a).total_seconds())
    return dict(acc)


def ticket_state_times(ticket: Ticket, now: datetime) -> dict[str, Any]:
    parts = []
    for status, a, b in _state_intervals(ticket, now):
        parts.append({"estado": status, "desde": a.isoformat() + "Z",
                      "hasta": b.isoformat() + "Z", "segundos": int((b - a).total_seconds())})
    return {"estados": parts}


# ─────────────────────────── resumen (KPIs) ───────────────────────────


def summary(db: Session, *, project: Optional[TicketProject] = None,
            desde: datetime | None = None, hasta: datetime | None = None) -> dict[str, Any]:
    now = datetime.utcnow()
    now_a = _aware(now)
    # Camino ligero (>10k tickets/año): columnas planas + agregados SQL, sin
    # materializar el ORM de events/comments por ticket.
    tickets = _scoped_rows(db, project, desde, hasta)
    facts = _event_facts(db, project, desde, hasta)
    comments = _comment_facts(db, project, desde, hasta)
    ctx = _MetricsContext(db)
    counts, transitions = facts["counts"], facts["transitions"]
    cc_cache: dict[str, Any] = {}

    closed = ts.closed_groups()
    live, resolved = [], []
    for t in tickets:
        (resolved if ctx.group(t) in closed else live).append(t)

    def secs(a, b):
        return (b - a).total_seconds() if a and b else None

    frt, tta, ttr_nat, ttr_work, ttr_free, ttr_cycle, ttc = [], [], [], [], [], [], []
    state_acc: dict[str, float] = defaultdict(float)
    reasign, inter = [], []
    escalados = 0
    for t in tickets:
        tid = str(t["id"])
        created = _aware(t["created_at"])
        if t["first_response_at"]:
            frt.append(secs(created, _aware(t["first_response_at"])))
        if t["first_assigned_at"]:
            tta.append(secs(created, _aware(t["first_assigned_at"])))
        if t["resolved_at"]:
            res_a = _aware(t["resolved_at"])
            ttr_nat.append(secs(created, res_a))
            ttr_work.append(sla.work_seconds(created, res_a, ctx.calendar_for(t), cc_cache))
            ttr_free.append(max(0.0, secs(created, res_a) - (t["pause_seconds"] or 0)))
            # Último ciclo: desde la última reapertura (o creación) hasta resolución.
            cycle_start = _aware(facts["reopen_last"].get(tid) or t["created_at"])
            ttr_cycle.append(secs(cycle_start, res_a))
        if t["closed_at"] and t["resolved_at"]:
            ttc.append(secs(_aware(t["resolved_at"]), _aware(t["closed_at"])))
        cur_status, cur_start = t["status"], created
        for old, new, ts_, _eid in transitions.get(tid, ()):
            state_acc[old or cur_status] += max(0.0, (_aware(ts_) - cur_start).total_seconds())
            cur_status, cur_start = new or cur_status, _aware(ts_)
        state_acc[cur_status] += max(0.0, (now_a - cur_start).total_seconds())
        reasign.append(max(0, counts.get((tid, "asignacion"), 0) - 1))
        pub, _pub_persona = comments.get(tid, (0, 0))
        inter.append(pub)
        escalados += counts.get((tid, "sla_incumplido"), 0)

    entries = db.query(TicketTimeEntry.actor_label, TicketTimeEntry.cost_center,
                       func.sum(TicketTimeEntry.minutes)) \
        .join(Ticket, TicketTimeEntry.ticket_id == Ticket.id)
    entries = _scope_filters(entries, project, desde, hasta) \
        .group_by(TicketTimeEntry.actor_label, TicketTimeEntry.cost_center)
    eff_by_actor: dict[str, int] = defaultdict(int)
    eff_by_cc: dict[str, int] = defaultdict(int)
    for actor, cc, total in entries.all():
        eff_by_actor[actor or "?"] += int(total or 0)
        eff_by_cc[cc or "sin centro"] += int(total or 0)

    resolved_ids = len(resolved)
    reopened = [t for t in tickets if (t["reopened_count"] or 0) > 0]
    fcr = [t for t in resolved
           if counts.get((str(t["id"]), "asignacion"), 0) <= 1
           and comments.get(str(t["id"]), (0, 0))[1] <= 1]

    sla_resp_eval = [t for t in tickets if t["sla_response_target_min"]]
    sla_res_eval = [t for t in tickets if t["sla_resolution_target_min"]]
    resp_ok = [t for t in sla_resp_eval
               if t["first_response_at"] and not t["sla_response_breached"]]
    res_ok = [t for t in sla_res_eval
              if t["resolved_at"] and not t["sla_resolution_breached"]]

    return {
        "generado": now.isoformat() + "Z",
        "volumen": {
            "total": len(tickets), "vivos": len(live), "resueltos": len(resolved),
            "sin_asignar": len([t for t in live if not t["assignee_label"]]),
        },
        "tiempos": {
            "frt_h": _dist(frt), "asignacion_h": _dist(tta),
            "ttr_natural_h": _dist(ttr_nat), "ttr_laboral_h": _dist(ttr_work),
            "ttr_sin_pausas_h": _dist(ttr_free), "ttr_ultimo_ciclo_h": _dist(ttr_cycle),
            "cierre_h": _dist(ttc),
        },
        "tiempo_por_estado_seg": dict(state_acc),
        "reaperturas": {
            "tickets_reabiertos": len(reopened),
            "total_reaperturas": sum(int(t["reopened_count"] or 0) for t in tickets),
            "tasa": round(len(reopened) / resolved_ids * 100, 1) if resolved_ids else None,
            "por_motivo": dict(_countby(reopened, lambda t: t["reopen_reason"] or "sin motivo")),
            "por_origen": dict(facts["reopen_origen"]),
        },
        "fcr": {"n": len(fcr), "tasa": round(len(fcr) / resolved_ids * 100, 1) if resolved_ids else None},
        "reasignaciones": {
            "media_por_ticket": round(sum(reasign) / len(tickets), 2) if tickets else 0,
            "total": sum(reasign),
        },
        "escalados_sla": escalados,
        "sla": {
            "respuesta": _sla_rate(sla_resp_eval, resp_ok),
            "resolucion": _sla_rate(sla_res_eval, res_ok),
            "por_prioridad": _sla_by(tickets, "priority"),
            "por_servicio": _sla_by(tickets, "service"),
            "por_cliente": _sla_by(tickets, "client"),
        },
        "esfuerzo": {
            "minutos_por_actor": dict(eff_by_actor),
            "minutos_por_centro_coste": dict(eff_by_cc),
            "total_min": sum(eff_by_actor.values()),
        },
        "interacciones_media": round(sum(inter) / len(tickets), 2) if tickets else 0,
        "csat": _csat(tickets),
        "pausa_media_seg": round(sum(int(t["pause_seconds"] or 0) for t in tickets) / len(tickets))
        if tickets else 0,
    }


def _countby(items: Iterable, key) -> dict[str, int]:
    acc: dict[str, int] = defaultdict(int)
    for i in items:
        acc[str(key(i))] += 1
    return dict(acc)


def _sla_rate(evals: list[Ticket], ok: list[Ticket]) -> dict[str, Any]:
    n = len(evals)
    return {"evaluados": n, "cumplidos": len(ok), "incumplidos": n - len(ok),
            "cumplimiento_pct": round(len(ok) / n * 100, 1) if n else None}


def _sla_by(tickets: list[dict], attr: str) -> dict[str, Any]:
    groups: dict[str, dict[str, int]] = defaultdict(lambda: {"evaluados": 0, "cumplidos": 0})
    for t in tickets:
        if not t["sla_resolution_target_min"]:
            continue
        key = t[attr] or "—"
        groups[key]["evaluados"] += 1
        if t["resolved_at"] and not t["sla_resolution_breached"]:
            groups[key]["cumplidos"] += 1
    return {
        k: {**v, "cumplimiento_pct": round(v["cumplidos"] / v["evaluados"] * 100, 1)}
        for k, v in groups.items() if v["evaluados"]
    }


def _csat(tickets: list[dict]) -> dict[str, Any]:
    scored = [t["csat_score"] for t in tickets if t["csat_score"] is not None]
    closed = [t for t in tickets if t["closed_at"]]
    return {
        "respuestas": len(scored),
        "media": round(sum(scored) / len(scored), 2) if scored else None,
        "tasa_respuesta_pct": round(len(scored) / len(closed) * 100, 1) if closed else None,
        "distribucion": dict(_countby(scored, str)),
    }


# ─────────────────────────── flujo / aging / calidad / productividad ───────────────────────────


def flow(db: Session, *, project: Optional[TicketProject] = None,
         desde: datetime | None = None, hasta: datetime | None = None,
         grain: str = "dia") -> dict[str, Any]:
    tickets = _scoped_rows(db, project, desde, hasta)
    bucket = lambda d: d.strftime("%Y-%m-%d") if grain == "dia" else f"{d.isocalendar().year}-S{d.isocalendar().week:02d}"
    entra = _countby(tickets, lambda t: bucket(t["created_at"]))
    sale = _countby([t for t in tickets if t["resolved_at"]], lambda t: bucket(t["resolved_at"]))
    puntos = sorted(set(entra) | set(sale))
    return {
        "granularidad": grain,
        "serie": [{"periodo": p, "creados": entra.get(p, 0), "resueltos": sale.get(p, 0),
                   "ratio": round(sale.get(p, 0) / entra[p], 2) if entra.get(p) else None}
                  for p in puntos],
        "por_canal": dict(_countby(tickets, lambda t: t["channel"] or "—")),
        "por_categoria": dict(_countby(tickets, lambda t: t["category"] or "—")),
        "por_dia_semana": dict(_countby(tickets, lambda t: t["created_at"].strftime("%A"))),
        "por_hora": dict(_countby(tickets, lambda t: t["created_at"].strftime("%H"))),
    }


def aging(db: Session, *, project: Optional[TicketProject] = None,
          stale_days: int = 7) -> dict[str, Any]:
    now = datetime.utcnow()
    q = db.query(Ticket).options(joinedload(Ticket.project))
    if project is not None:
        q = q.filter(Ticket.project_id == project.id)
    live = [t for t in q.all() if ts.status_group(t.project, t.status) in ts.live_groups()]

    def age_d(t):
        return (now - t.created_at).days

    buckets = {"0-2d": 0, "3-7d": 0, "8-30d": 0, ">30d": 0}
    for t in live:
        d = age_d(t)
        buckets["0-2d" if d <= 2 else "3-7d" if d <= 7 else "8-30d" if d <= 30 else ">30d"] += 1
    ctx = ts._out_context(db, live)
    sla_cache = ctx["sla"]
    return {
        "abiertos": len(live),
        "tramos": buckets,
        "sin_asignar": [ts.ticket_out(db, t, ctx=ctx) for t in live if not t.assignee_label],
        "sin_actualizar": [ts.ticket_out(db, t, ctx=ctx) for t in live
                           if (now - t.updated_at).days >= stale_days],
        "en_pausa": [ts.ticket_out(db, t, ctx=ctx)
                     for t in live if ts.status_group(t.project, t.status) == STATUS_GROUP_PAUSE or t.sla_paused_at],
        "por_prioridad": dict(_countby(live, lambda t: t.priority)),
        "por_estado": dict(_countby(live, lambda t: t.status)),
        "sla_en_riesgo": [ts.ticket_out(db, t, ctx=ctx) for t in live
                          if (st := sla.sla_status(db, t, cache=sla_cache)) and any(
                              v and v["estado"] in ("aviso", "escalado", "incumplido")
                              for v in (st["respuesta"], st["resolucion"]))],
    }


def quality(db: Session, *, project: Optional[TicketProject] = None) -> dict[str, Any]:
    tickets = _scoped_rows(db, project, None, None)
    ctx = _MetricsContext(db)
    facts = _event_facts(db, project, None, None, with_transitions=False)
    resolved = [t for t in tickets
                if ctx.group(t) == STATUS_GROUP_DONE or t["resolved_at"]]
    return {
        "tickets": len(tickets),
        "sin_categoria": len([t for t in tickets if not t["category"]]),
        "sin_servicio": len([t for t in tickets if not t["service"]]),
        "resueltos_sin_codigo": len([t for t in resolved if not t["resolution_code"]]),
        "reclasificados_tarde": facts["late_cat"],
        "pausas_anomalas_24h": len([t for t in tickets if (t["pause_seconds"] or 0) > 24 * 3600]),
        "cerrados_sin_csat": len([t for t in tickets if t["closed_at"] and t["csat_score"] is None]),
    }


def productivity(db: Session, *, project: Optional[TicketProject] = None,
                 desde: datetime | None = None, hasta: datetime | None = None) -> dict[str, Any]:
    tickets = _scoped_rows(db, project, desde, hasta)
    resolved = [t for t in tickets if t["resolved_at"]]
    by_actor: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"resueltos": 0, "ttr_h": [], "frt_h": [], "reaperturas": 0,
                 "minutos": 0, "csat": []})
    for t in resolved:
        actor = t["assignee_label"] or "sin asignar"
        a = by_actor[actor]
        a["resueltos"] += 1
        a["reaperturas"] += int(t["reopened_count"] or 0)
        if t["csat_score"] is not None:
            a["csat"].append(t["csat_score"])
        if t["first_response_at"]:
            a["frt_h"].append((_aware(t["first_response_at"]) - _aware(t["created_at"])).total_seconds() / 3600)
        a["ttr_h"].append((_aware(t["resolved_at"]) - _aware(t["created_at"])).total_seconds() / 3600)
    entries = _scope_filters(
        db.query(TicketTimeEntry.actor_label, func.sum(TicketTimeEntry.minutes))
        .join(Ticket, TicketTimeEntry.ticket_id == Ticket.id),
        project, desde, hasta).group_by(TicketTimeEntry.actor_label)
    for actor, total in entries.all():
        by_actor[actor or "?"]["minutos"] += int(total or 0)
    out = {}
    for actor, a in by_actor.items():
        out[actor] = {
            "resueltos": a["resueltos"],
            "ttr_mediana_h": percentile(a["ttr_h"], 0.5),
            "ttr_p90_h": percentile(a["ttr_h"], 0.9),
            "frt_mediana_h": percentile(a["frt_h"], 0.5),
            "reaperturas": a["reaperturas"],
            "minutos_imputados": a["minutos"],
            "csat_media": round(sum(a["csat"]) / len(a["csat"]), 2) if a["csat"] else None,
        }
    return {"por_persona_o_agente": out}


# ─────────────────────────── exportación (dato crudo) ───────────────────────────


def raw_tickets(db: Session, *, project: Optional[TicketProject] = None,
                desde: datetime | None = None, hasta: datetime | None = None,
                limit: int = 5000) -> list[dict[str, Any]]:
    tickets = _scoped(db, project, desde, hasta)[:limit]
    ctx = ts._out_context(db, tickets)
    return [ts.ticket_out(db, t, full=False, ctx=ctx) for t in tickets]


def raw_events(db: Session, *, project: Optional[TicketProject] = None,
               desde: datetime | None = None, hasta: datetime | None = None,
               limit: int = 20000) -> list[dict[str, Any]]:
    q = (db.query(TicketEvent).join(Ticket, TicketEvent.ticket_id == Ticket.id)
         .options(joinedload(TicketEvent.ticket)))
    if project is not None:
        q = q.filter(Ticket.project_id == project.id)
    if desde:
        q = q.filter(TicketEvent.created_at >= desde.replace(tzinfo=None))
    if hasta:
        q = q.filter(TicketEvent.created_at <= hasta.replace(tzinfo=None))
    return [
        {"ticket": e.ticket.code, "tipo": e.kind, "actor": e.actor_label,
         "actor_tipo": e.actor_kind, "campo": e.field, "antes": e.old_value,
         "despues": e.new_value, "texto": e.text,
         "fecha": e.created_at.isoformat() + "Z"}
        for e in q.order_by(TicketEvent.created_at).limit(limit).all()
    ]


# ─────────────────────────── mapa de flujo entre proyectos/equipos/personas ───────────────────────────


def _actor_index(db: Session) -> dict[str, dict[str, Any]]:
    """label → {tipo, equipo} para personas (membership) y agentes (department_id)."""
    from app.models.agent import Agent
    from app.models.department import Department
    from app.models.tenant import TenantMembership
    from app.models.user import User

    dept_names = {str(d.id): d.name for d in db.query(Department).all()}
    idx: dict[str, dict[str, Any]] = {}
    for name, dept_id in db.query(Agent.name, Agent.department_id).all():
        idx[name] = {"tipo": "agente", "equipo": dept_names.get(str(dept_id))}
    rows = (db.query(User, TenantMembership.department_id)
            .outerjoin(TenantMembership, TenantMembership.user_id == User.id).all())
    for u, dept_id in rows:
        label = u.display_name
        idx.setdefault(label, {"tipo": "persona",
                               "equipo": dept_names.get(str(dept_id))})
    return idx


def mapa(db: Session, *, project: Optional[TicketProject] = None,
         desde: datetime | None = None, hasta: datetime | None = None) -> dict[str, Any]:
    """Visión unificada: dónde nacen los tickets (canal → proyecto), dónde están
    (proyecto → responsable actual), cómo se traspasan entre personas (eventos
    'asignacion') y entre proyectos (vínculos entre proyectos distintos)."""
    from sqlalchemy.orm import aliased

    from app.models.department import Department
    from app.models.ticket import TicketLink

    rows = _scoped_rows(db, project, desde, hasta)
    ctx = _MetricsContext(db)
    dept_by_id = {str(d.id): d for d in db.query(Department).all()}

    origen_tot: dict[str, int] = defaultdict(int)
    nacimiento: dict[tuple[str, str], int] = defaultdict(int)
    destino: dict[tuple[str, str], int] = defaultdict(int)
    resp_tot: dict[str, int] = defaultdict(int)
    resp_tipo: dict[str, str] = {}
    proj_tot: dict[str, int] = defaultdict(int)
    proj_vivos: dict[str, int] = defaultdict(int)

    for t in rows:
        canal = t["channel"] or "consola"
        pk = str(t["project_id"])
        origen_tot[canal] += 1
        nacimiento[(canal, pk)] += 1
        proj_tot[pk] += 1
        if ctx.group(t) != "cerrado":
            proj_vivos[pk] += 1
        label = t["assignee_label"] or "sin asignar"
        destino[(pk, label)] += 1
        resp_tot[label] += 1
        if t["assignee_agent_id"]:
            resp_tipo[label] = "agente"
        elif t["assignee_user_id"]:
            resp_tipo.setdefault(label, "persona")

    # Traspasos persona↔persona: aristas old_value → new_value del event log.
    handoff_q = (db.query(TicketEvent.old_value, TicketEvent.new_value, func.count())
                 .join(Ticket, TicketEvent.ticket_id == Ticket.id)
                 .filter(TicketEvent.kind == "asignacion")
                 .group_by(TicketEvent.old_value, TicketEvent.new_value))
    traspasos = [
        {"desde": old or "sin asignar", "hasta": new or "sin asignar", "n": n}
        for old, new, n in _scope_filters(handoff_q, project, desde, hasta).all()
        if (new or "sin asignar") != (old or "sin asignar")
    ]

    # Flujos entre proyectos: vínculos cuyos extremos cuelgan de proyectos distintos.
    T2 = aliased(Ticket)
    links_q = (db.query(Ticket.project_id, T2.project_id, TicketLink.kind, func.count())
               .join(Ticket, TicketLink.from_id == Ticket.id)
               .join(T2, TicketLink.to_id == T2.id)
               .group_by(Ticket.project_id, T2.project_id, TicketLink.kind))
    entre: dict[tuple[str, str], dict[str, Any]] = {}
    for fp, tp, kind, n in _scope_filters(links_q, project, desde, hasta).all():
        if str(fp) == str(tp):
            continue
        edge = entre.setdefault((str(fp), str(tp)), {"n": 0, "tipos": defaultdict(int)})
        edge["n"] += n
        edge["tipos"][kind] += n

    def proj_key(pid: str) -> str:
        p = ctx.projects.get(pid)
        return p.key if p else pid[:8]

    actor_idx = _actor_index(db)

    def nodo_responsable(label: str) -> dict[str, Any]:
        meta = actor_idx.get(label) or {}
        return {"id": label, "nombre": label,
                "tipo": resp_tipo.get(label) or meta.get("tipo")
                        or ("sin_asignar" if label == "sin asignar" else "persona"),
                "equipo": meta.get("equipo"),
                "total": resp_tot.get(label, 0)}

    proyectos = []
    equipos: dict[str, dict[str, Any]] = {}
    for pid, p in ctx.projects.items():
        if project is not None and pid != str(project.id):
            continue
        d = dept_by_id.get(str(p.department_id)) if p.department_id else None
        proyectos.append({"id": p.key, "key": p.key, "nombre": p.name,
                          "equipo": d.name if d else None,
                          "equipo_color": d.color if d else None,
                          "total": proj_tot.get(pid, 0),
                          "vivos": proj_vivos.get(pid, 0)})
        if d:
            e = equipos.setdefault(str(d.id), {"id": str(d.id), "nombre": d.name,
                                               "color": d.color, "total": 0})
            e["total"] += proj_tot.get(pid, 0)

    return {
        "total": len(rows),
        "origenes": [{"id": k, "nombre": k, "total": v}
                     for k, v in sorted(origen_tot.items(), key=lambda kv: -kv[1])],
        "proyectos": sorted(proyectos, key=lambda p: -p["total"]),
        "equipos": sorted(equipos.values(), key=lambda e: -e["total"]),
        "responsables": sorted((nodo_responsable(l) for l in resp_tot),
                               key=lambda r: -r["total"]),
        "flujos": {
            "nacimiento": [{"desde": c, "hasta": proj_key(pid), "n": n}
                           for (c, pid), n in sorted(nacimiento.items(), key=lambda kv: -kv[1])],
            "destino": [{"desde": proj_key(pid), "hasta": lab, "n": n}
                        for (pid, lab), n in sorted(destino.items(), key=lambda kv: -kv[1])],
        },
        "traspasos": sorted(traspasos, key=lambda e: -e["n"]),
        "entre_proyectos": [{"desde": proj_key(fp), "hasta": proj_key(tp),
                             "n": e["n"], "tipos": dict(e["tipos"])}
                            for (fp, tp), e in sorted(entre.items(), key=lambda kv: -kv[1]["n"])],
    }
