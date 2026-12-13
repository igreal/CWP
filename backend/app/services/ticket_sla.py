"""Motor de SLA de tickets: calendarios laborales, reloj con pausa, objetivos
múltiples (respuesta / resolución) e incumplimiento con causa.

Modelo: los plazos se fijan una vez (`sla_*_due` = creación + objetivo en minutos
**laborales** del calendario) y el tiempo consumido se calcula como tiempo laboral
transcurrido menos el tiempo laboral pasado en pausa (`pause_work_seconds`). Así el
reloj se pausa sin mover plazos y la pausa queda además medida como métrica propia
(`pause_seconds`, en segundos naturales).

- ``policy_for``: elige la política más específica (proyecto > servicio > cliente,
  y siempre prioridad igual). Sin política o sin calendario → tiempo natural 24/7.
- ``apply_sla``: fija objetivos y plazos al crear el ticket; ``recalc_sla`` conserva
  los objetivos originales y recalcula tras cambio de prioridad.
- ``pause_clock`` / ``resume_clock``: al entrar/salir de estados de grupo ``pausa``.
- ``sla_status``: estado actual (cumplido · en_curso · aviso · escalado · incumplido)
  por cada reloj, para badges e informes. ``check_breach`` marca la incidencia una vez.
"""
from __future__ import annotations

from datetime import date, datetime, time as dtime, timedelta, timezone
from typing import Any, Optional
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models.ticket import (
    STATUS_GROUP_PAUSE,
    Ticket,
    TicketCalendar,
    TicketProject,
    TicketSlaPolicy,
)

DEFAULT_TZ = "Europe/Madrid"


def _aware(d: datetime) -> datetime:
    """Los timestamps se guardan naive-UTC: los hace aware para la aritmética con TZ."""
    return d if d.tzinfo is not None else d.replace(tzinfo=timezone.utc)


def _cal_tz(cal: Optional[TicketCalendar]) -> ZoneInfo:
    try:
        return ZoneInfo((cal.timezone if cal else None) or DEFAULT_TZ)
    except Exception:
        return ZoneInfo(DEFAULT_TZ)


def _schedule(cal: Optional[TicketCalendar]) -> dict[str, list[dict[str, str]]]:
    sc = (cal.schedule or {}) if cal else {}
    return sc.get("dias") or {}


def _holidays(cal: Optional[TicketCalendar]) -> set[date]:
    sc = (cal.schedule or {}) if cal else {}
    out: set[date] = set()
    for raw in sc.get("festivos") or []:
        try:
            out.add(date.fromisoformat(str(raw)[:10]))
        except ValueError:
            continue
    return out


def _hhmm(raw: str) -> dtime:
    h, m = str(raw).split(":")[:2]
    return dtime(int(h), int(m))


class _CompiledCalendar:
    """Calendario precompilado: tramos ya parseados a (desde, hasta) por día de
    semana, festivos y tz — se construye una sola vez por calendario."""

    __slots__ = ("dias", "holidays", "tz", "windows")

    def __init__(self, cal: Optional[TicketCalendar]):
        self.dias = _schedule(cal)
        self.holidays = _holidays(cal)
        self.tz = _cal_tz(cal)
        self.windows: dict[str, list[tuple[dtime, dtime]]] = {}
        for wd, tramos in self.dias.items():
            parsed = []
            for w in tramos or []:
                try:
                    a, b = _hhmm(w.get("desde", "00:00")), _hhmm(w.get("hasta", "23:59"))
                    if b > a:
                        parsed.append((a, b))
                except Exception:
                    continue
            self.windows[str(wd)] = parsed


def _compiled(cal: Optional[TicketCalendar], cache: Optional[dict] = None) -> "_CompiledCalendar":
    """`_CompiledCalendar` con memoización por request (bucket ``cc`` del cache SLA)."""
    if cache is None:
        return _CompiledCalendar(cal)
    key = str(cal.id) if cal is not None else "none"
    store = cache.setdefault("cc", {})
    if key not in store:
        store[key] = _CompiledCalendar(cal)
    return store[key]


def _day_windows(day: date, cc: _CompiledCalendar) -> list[tuple[datetime, datetime]]:
    """Tramos laborales del día (UTC aware) según el calendario."""
    tramos = cc.windows.get(str(day.weekday()))
    if not tramos or day in cc.holidays:
        return []
    out = []
    for ha, hb in tramos:
        a = datetime.combine(day, ha, cc.tz)
        b = datetime.combine(day, hb, cc.tz)
        out.append((a.astimezone(timezone.utc), b.astimezone(timezone.utc)))
    return out


def work_seconds(start: datetime, end: datetime, cal: Optional[TicketCalendar],
                 cache: Optional[dict] = None) -> float:
    """Segundos laborales en [start, end]. Sin calendario/horario → tiempo natural 24/7."""
    start, end = _aware(start), _aware(end)
    if end <= start:
        return 0.0
    cc = _compiled(cal, cache)
    if not cc.dias:
        return (end - start).total_seconds()
    d0, d1 = start.astimezone(cc.tz).date(), end.astimezone(cc.tz).date()
    total = 0.0
    day = d0
    while day <= d1:
        for a, b in _day_windows(day, cc):
            lo, hi = max(a, start), min(b, end)
            if hi > lo:
                total += (hi - lo).total_seconds()
        day += timedelta(days=1)
    return total


def add_work_seconds(start: datetime, seconds: float, cal: Optional[TicketCalendar]) -> datetime:
    """start + N segundos laborales. Sin calendario/horario → tiempo natural."""
    start = _aware(start)
    cc = _CompiledCalendar(cal)
    if not cc.dias:
        return start + timedelta(seconds=seconds)
    tz = cc.tz
    remaining = float(seconds)
    day = start.astimezone(tz).date()
    cursor = start
    while True:
        for a, b in _day_windows(day, cc):
            if b <= cursor:
                continue
            lo = max(a, cursor)
            span = (b - lo).total_seconds()
            if span >= remaining:
                return lo + timedelta(seconds=remaining)
            remaining -= span
            cursor = b
        day += timedelta(days=1)
        cursor = datetime.combine(day, dtime(0, 0), tz).astimezone(timezone.utc)


# ─────────────────────────── selección de política y calendario ───────────────────────────


def _cached_get(db: Session, cache: Optional[dict], bucket: str, model, pk):
    """db.get con cache por request: un dict compartido por quien serializa muchos tickets."""
    if pk is None:
        return None
    if cache is None:
        return db.get(model, pk)
    store = cache.setdefault(bucket, {})
    key = str(pk)
    if key not in store:
        store[key] = db.get(model, pk)
    return store[key]


def _active_policies(db: Session, cache: Optional[dict]) -> list[TicketSlaPolicy]:
    if cache is None:
        return db.query(TicketSlaPolicy).filter(TicketSlaPolicy.active.is_(True)).all()
    if "policies" not in cache:
        cache["policies"] = (
            db.query(TicketSlaPolicy).filter(TicketSlaPolicy.active.is_(True)).all()
        )
    return cache["policies"]


def calendar_for(db: Session, ticket: Ticket, cache: Optional[dict] = None) -> Optional[TicketCalendar]:
    pol = policy_for(db, ticket, cache)
    if pol and pol.calendar_id:
        return _cached_get(db, cache, "calendars", TicketCalendar, pol.calendar_id)
    project = ticket.project or _cached_get(db, cache, "projects", TicketProject, ticket.project_id)
    if project and project.default_calendar_id:
        return _cached_get(db, cache, "calendars", TicketCalendar, project.default_calendar_id)
    return None


def policy_for(db: Session, ticket: Ticket, cache: Optional[dict] = None) -> Optional[TicketSlaPolicy]:
    pols = [p for p in _active_policies(db, cache) if p.priority == ticket.priority]
    best, best_score = None, -1
    for p in pols:
        if p.project_id and str(p.project_id) != str(ticket.project_id):
            continue
        if p.service and p.service != (ticket.service or ""):
            continue
        if p.client and p.client != (ticket.client or ""):
            continue
        score = bool(p.project_id) + bool(p.service) + bool(p.client)
        if score > best_score:
            best, best_score = p, score
    return best


# ─────────────────────────── reloj: aplicar, pausar, reanudar ───────────────────────────


def apply_sla(db: Session, ticket: Ticket, *, now: datetime | None = None) -> None:
    """Fija objetivos y plazos del ticket según la política vigente (alta y recálculo)."""
    now = now or datetime.utcnow()
    pol = policy_for(db, ticket)
    cal = calendar_for(db, ticket)
    base = ticket.created_at or now
    resp = (pol.response_min if pol else None)
    res = (pol.resolution_min if pol else None)
    # Conserva el objetivo original la primera vez que se fija (auditoría de recálculos).
    if ticket.sla_response_target_min_orig is None and resp is not None:
        ticket.sla_response_target_min_orig = resp
    if ticket.sla_resolution_target_min_orig is None and res is not None:
        ticket.sla_resolution_target_min_orig = res
    ticket.sla_response_target_min = resp
    ticket.sla_resolution_target_min = res
    ticket.sla_response_due = (
        add_work_seconds(base, resp * 60, cal) if resp else None)
    ticket.sla_resolution_due = (
        add_work_seconds(base, res * 60, cal) if res else None)


def recalc_sla(db: Session, ticket: Ticket) -> None:
    """Tras cambio de prioridad (o de servicio/cliente): conserva originales y replanifica."""
    apply_sla(db, ticket)
    ticket.sla_response_breached = False
    ticket.sla_resolution_breached = False
    ticket.sla_breach_reason = None


def pause_clock(ticket: Ticket, now: datetime) -> None:
    if ticket.sla_paused_at is None:
        ticket.sla_paused_at = now


def resume_clock(db: Session, ticket: Ticket, now: datetime, cache: Optional[dict] = None) -> None:
    if ticket.sla_paused_at is None:
        return
    start = _aware(ticket.sla_paused_at)
    cal = calendar_for(db, ticket, cache)
    ticket.pause_seconds = int(ticket.pause_seconds or 0) + int((_aware(now) - start).total_seconds())
    ticket.pause_work_seconds = int(ticket.pause_work_seconds or 0) + int(work_seconds(start, _aware(now), cal, cache))
    ticket.sla_paused_at = None


def paused_now(db: Session, ticket: Ticket, now: datetime,
               cache: Optional[dict] = None) -> tuple[int, int]:
    """(pausa natural, pausa laboral) incluyendo la pausa en curso si la hay."""
    nat, work = int(ticket.pause_seconds or 0), int(ticket.pause_work_seconds or 0)
    if ticket.sla_paused_at is not None:
        start = _aware(ticket.sla_paused_at)
        cal = calendar_for(db, ticket, cache)
        nat += int((_aware(now) - start).total_seconds())
        work += int(work_seconds(start, _aware(now), cal, cache))
    return nat, work


# ─────────────────────────── estado del SLA ───────────────────────────


def _clock_status(consumed_min: float, target_min: int, met: bool, breached: bool,
                  warn_pct: int, escalate_pct: int) -> str:
    if breached:
        return "incumplido"
    if met:
        return "cumplido"
    pct = (consumed_min / target_min * 100) if target_min else 0
    if pct >= escalate_pct:
        return "escalado"
    if pct >= warn_pct:
        return "aviso"
    return "en_curso"


def sla_status(db: Session, ticket: Ticket, *, now: datetime | None = None,
               cache: Optional[dict] = None) -> dict[str, Any]:
    """Estado de los dos relojes (respuesta y resolución) para UI y reporting.
    Solo lectura: el incumplimiento se deriva del plazo aunque el barrido del
    ticker aún no haya escrito la marca ``breached``."""
    now = now or datetime.utcnow()
    cal = calendar_for(db, ticket, cache)
    pol = policy_for(db, ticket, cache)
    warn = pol.warn_pct if pol else 75
    esc = pol.escalate_pct if pol else 90
    _, paused_work = paused_now(db, ticket, now, cache)

    def one(target_min: int | None, met_at: datetime | None, due: datetime | None,
            breached: bool) -> dict[str, Any] | None:
        if not target_min or not due:
            return None
        end = met_at or (ticket.sla_paused_at or now)
        consumed = max(0.0, work_seconds(ticket.created_at, end, cal, cache) - paused_work) / 60
        pct = consumed / target_min * 100 if target_min else 0
        is_breached = breached or (not met_at and _aware(due) <= _aware(now))
        return {
            "objetivo_min": target_min,
            "objetivo_inicial_min": None,
            "limite": due.isoformat() + "Z",
            "cumplido_en": met_at.isoformat() + "Z" if met_at else None,
            "consumido_min": round(consumed, 1),
            "pct": round(pct, 1),
            "estado": _clock_status(consumed, target_min, bool(met_at), is_breached, warn, esc),
        }

    resp = one(ticket.sla_response_target_min, ticket.first_response_at,
               ticket.sla_response_due, ticket.sla_response_breached)
    res = one(ticket.sla_resolution_target_min, ticket.resolved_at,
              ticket.sla_resolution_due, ticket.sla_resolution_breached)
    if resp:
        resp["objetivo_inicial_min"] = ticket.sla_response_target_min_orig
    if res:
        res["objetivo_inicial_min"] = ticket.sla_resolution_target_min_orig
    nat_pause, _ = paused_now(db, ticket, now, cache)
    return {
        "respuesta": resp,
        "resolucion": res,
        "pausado": ticket.sla_paused_at is not None,
        "pausa_natural_seg": nat_pause,
        "incumplimiento_causa": ticket.sla_breach_reason,
        "calendario": cal.name if cal else None,
        "politica": str(pol.id) if pol else None,
    }


def check_breach(db: Session, ticket: Ticket, *, now: datetime | None = None,
                 on_breach=None) -> None:
    """Marca `breached` la primera vez que se supera el plazo sin cumplir. ``on_breach``
    es un callback(kind, ticket) para registrar evento/avisos."""
    now = now or datetime.utcnow()
    if (ticket.sla_response_due and not ticket.first_response_at
            and not ticket.sla_response_breached and _aware(ticket.sla_response_due) <= _aware(now)):
        ticket.sla_response_breached = True
        if on_breach:
            on_breach("respuesta", ticket)
    if (ticket.sla_resolution_due and not ticket.resolved_at
            and not ticket.sla_resolution_breached and _aware(ticket.sla_resolution_due) <= _aware(now)):
        ticket.sla_resolution_breached = True
        if on_breach:
            on_breach("resolucion", ticket)


# ─────────────────────────── CRUD de calendarios y políticas ───────────────────────────


def validate_schedule(schedule: dict) -> dict:
    dias = (schedule or {}).get("dias") or {}
    for k, tramos in dias.items():
        if str(k) not in {str(i) for i in range(7)}:
            raise ValueError(f"Día de calendario no válido: {k} (0=lunes … 6=domingo)")
        for w in tramos or []:
            a, b = _hhmm(w.get("desde", "")), _hhmm(w.get("hasta", ""))
            if b <= a:
                raise ValueError(f"Tramo laboral inválido {w.get('desde')}–{w.get('hasta')}")
    for f in (schedule or {}).get("festivos") or []:
        date.fromisoformat(str(f)[:10])
    return {"dias": dias, "festivos": list((schedule or {}).get("festivos") or [])}


def calendar_out(c: TicketCalendar) -> dict[str, Any]:
    return {"id": str(c.id), "nombre": c.name, "timezone": c.timezone,
            "schedule": c.schedule or {}, "creado": c.created_at.isoformat() + "Z" if c.created_at else None}


def policy_out(p: TicketSlaPolicy) -> dict[str, Any]:
    return {
        "id": str(p.id), "proyecto_id": str(p.project_id) if p.project_id else None,
        "prioridad": p.priority, "servicio": p.service, "cliente": p.client,
        "calendario_id": str(p.calendar_id) if p.calendar_id else None,
        "calendario": p.calendar.name if p.calendar else None,
        "respuesta_min": p.response_min, "resolucion_min": p.resolution_min,
        "aviso_pct": p.warn_pct, "escalado_pct": p.escalate_pct,
        "activa": p.active,
    }


DEFAULT_SCHEDULE_8_18 = {
    "dias": {str(i): [{"desde": "08:00", "hasta": "18:00"}] for i in range(5)},
    "festivos": [],
}
