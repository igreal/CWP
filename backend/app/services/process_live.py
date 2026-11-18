"""Procesos en vivo: el mapa de un proceso con el estado real de su ejecución.

Junta, para cada paso del proceso, lo que está pasando de verdad:

- **Instancias** (piezas, expedientes…): las lee una tool MCP configurada en ``OrgProcess.tracking``
  (p. ej. ``sheets_consultar`` sobre el backlog) y las sitúa en un paso según su estado y su
  responsable. Si no hay seguimiento configurado, las instancias se deducen de las referencias
  (``SUB-2026-0007``…) que aparecen en el trabajo de los agentes.
- **Trabajo de los agentes** del paso: ciclos, aprobaciones, mensajes del bus, avisos, consultas,
  tareas programadas y encargos de expedientes.
- **Bloqueos**: esperas a una persona, mensajes retenidos o con error, ciclos fallidos, avisos de
  problema o fallo, tareas programadas con error e instancias paradas o devueltas.

Estados de un paso: ``bloqueado`` > ``en_ejecucion`` > ``pendiente`` > ``hecho`` > ``inactivo``.
"""
from __future__ import annotations

import json
import re
import threading
import time
from datetime import datetime, timedelta
from typing import Any, Iterable, Optional

from sqlalchemy.orm import Session

from app.models.agent import Agent
from app.models.org import OrgPosition, OrgProcess, OrgProcessStep

DEFAULT_REF = r"\b[A-Z]{2,6}-\d{4}-\d{3,5}\b"
FASES = ("bloqueado", "en_ejecucion", "pendiente", "hecho")
_CACHE_TTL = 60
_cache: dict[str, tuple[float, dict[str, Any]]] = {}
_cache_lock = threading.Lock()


def _iso(d: Optional[datetime]) -> Optional[str]:
    return d.isoformat() + "Z" if d else None


def _parse_dt(v: Any) -> Optional[datetime]:
    if not v:
        return None
    s = str(v).strip().replace("T", " ")[:19]
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            return datetime.strptime(s[: len(datetime.now().strftime(fmt))], fmt)
        except ValueError:
            continue
    return None


def _norm(s: Any) -> str:
    return " ".join(str(s or "").strip().lower().split())


def _refs(pattern: re.Pattern[str], *texts: Any) -> list[str]:
    out: list[str] = []
    for t in texts:
        if t is None:
            continue
        if not isinstance(t, str):
            try:
                t = json.dumps(t, ensure_ascii=False, default=str)[:4000]
            except (TypeError, ValueError):
                t = str(t)
        for m in pattern.findall(t):
            if m not in out:
                out.append(m)
    return out


# ─────────────────────────── seguimiento (instancias) ───────────────────────────


def _read_tracking_source(db: Session, proc: OrgProcess, refresh: bool) -> dict[str, Any]:
    """Registros de la fuente de seguimiento (tool MCP), con caché de 60 s por proceso."""
    cfg = proc.tracking or {}
    src = cfg.get("fuente") or {}
    if not src.get("tool"):
        return {"configurado": False}
    key = f"{proc.id}:{json.dumps(src, sort_keys=True, default=str)}"
    now = time.time()
    with _cache_lock:
        hit = _cache.get(key)
    if hit and not refresh and now - hit[0] < _CACHE_TTL:
        return hit[1]
    from app.models.mcp_server import McpServer
    from app.services.integration_service import apply_ctx
    from app.services.mcp_client import call_mcp_tool

    out: dict[str, Any] = {"configurado": True, "fuente": f"{src.get('mcp')} · {src['tool']}", "leido": _iso(datetime.utcnow())}
    server = db.query(McpServer).filter(McpServer.slug == src.get("mcp")).first()
    if server is None:
        out.update(ok=False, error=f"No existe el conector «{src.get('mcp')}»", registros=[])
    else:
        tool = next((t for t in server.tools if t.name == src["tool"]), None)
        res = call_mcp_tool(server, src["tool"], apply_ctx(db, tool, server, src["tool"], dict(src.get("args") or {})))
        data = res.get("data") if res.get("ok") else None
        if not res.get("ok") or not isinstance(data, dict) or data.get("ok") is False:
            err = (data or {}).get("error") if isinstance(data, dict) else None
            out.update(ok=False, error=str(err or res.get("error") or "La fuente no respondió")[:400], registros=[])
        else:
            regs = data.get(src.get("registros") or "registros") or []
            out.update(ok=True, error=None, registros=[r for r in regs if isinstance(r, dict)])
    with _cache_lock:
        _cache[key] = (now, out)
    return out


def _field(rec: dict[str, Any], col: Optional[str]) -> Any:
    if not col:
        return None
    if col in rec:
        return rec[col]
    n = _norm(col)
    return next((v for k, v in rec.items() if _norm(k) == n), None)


def place_instances(records: list[dict[str, Any]], cfg: dict[str, Any], steps: list[OrgProcessStep],
                    lane_actor: dict[str, str], now: Optional[datetime] = None) -> list[dict[str, Any]]:
    """Sitúa cada registro en un paso. ``lane_actor``: clave de carril → código del actor (DW-03, HUM-04)."""
    now = now or datetime.utcnow()
    estados = {_norm(k): v if isinstance(v, list) else [v] for k, v in (cfg.get("estados") or {}).items()}
    terminales = {_norm(k): v for k, v in (cfg.get("terminales") or {}).items()}
    retrabajo = {_norm(x) for x in cfg.get("retrabajo") or []}
    bloqueo_h = float(cfg.get("bloqueo_horas") or 48)
    by_key = {s.key: s for s in steps}
    actor_of_step = {s.key: lane_actor.get(s.lane_key or "", "") for s in steps}
    out = []
    for r in records:
        ref = str(_field(r, cfg.get("id") or "ID") or "").strip()
        if not ref:
            continue
        estado = str(_field(r, cfg.get("estado") or "Estado") or "").strip()
        resp = str(_field(r, cfg.get("responsable")) or "").strip()
        cands = [k for k in estados.get(_norm(estado), []) if k in by_key]
        paso = None
        if cands:
            code = (re.findall(r"(?:DW|HUM)-\d\d", resp.upper()) or [""])[0]
            paso = next((k for k in cands if code and actor_of_step.get(k) == code), cands[0])
        upd = _parse_dt(_field(r, cfg.get("actualizado")))
        if upd:  # la fuente escribe hora local (zona del proceso) → UTC
            from datetime import timezone
            from zoneinfo import ZoneInfo

            upd = upd.replace(tzinfo=ZoneInfo(cfg.get("zona") or "Europe/Madrid")).astimezone(timezone.utc).replace(tzinfo=None)
        horas = round((now - upd).total_seconds() / 3600, 1) if upd else None
        term = terminales.get(_norm(estado))
        if term:
            fase, motivo = ("hecho" if term == "hecho" else "descartado"), None
        elif _norm(estado) in retrabajo:
            fase, motivo = "bloqueado", f"{estado}: corrección pendiente"
        elif paso is None:
            fase, motivo = "pendiente", f"Estado «{estado or 'vacío'}» sin paso asignado"
        elif horas is not None and horas > bloqueo_h:
            fase, motivo = "bloqueado", f"Sin cambios desde hace {int(horas)} h"
        else:
            fase, motivo = "pendiente", None
        out.append({
            "ref": ref, "titulo": str(_field(r, cfg.get("titulo")) or "")[:200], "estado": estado, "paso": paso,
            "fase": fase, "motivo": motivo, "responsable": resp or None, "actualizado": _iso(upd), "horas_sin_cambio": horas,
            "fecha": str(_field(r, cfg.get("fecha")) or "") or None, "fuente": "seguimiento",
        })
    return out


# ─────────────────────────── trabajo de los agentes ───────────────────────────


def _activity(db: Session, agents: list[Agent], since: datetime, pattern: re.Pattern[str]) -> list[dict[str, Any]]:
    """Trabajo de los agentes desde ``since``: [{agente, tipo, fase, titulo, desde, refs, enlace, motivo}]."""
    from app.models.agent_bus import AgentNotice, BusMessage
    from app.models.agent_run import (
        RUN_STATUS_COMPLETED,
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
    )
    from app.models.agent_schedule import AgentScheduleState
    from app.models.case import STEP_DONE, STEP_PENDING, STEP_REVIEW, STEP_RUNNING, CaseStep
    from app.models.conversation import ConversationSession

    ids = [a.id for a in agents]
    if not ids:
        return []
    by_id = {str(a.id): a for a in agents}
    by_slug = {a.slug: a for a in agents}
    now = datetime.utcnow()
    out: list[dict[str, Any]] = []

    def add(agent: Agent, tipo: str, fase: str, titulo: str, desde: Optional[datetime], refs: list[str],
            enlace: Optional[dict[str, Any]] = None, motivo: Optional[str] = None, espera_persona: bool = False) -> None:
        out.append({"agente": agent.slug, "tipo": tipo, "fase": fase, "titulo": (titulo or "")[:200],
                    "desde": _iso(desde), "refs": refs, "enlace": enlace, "motivo": motivo,
                    "espera_persona": espera_persona})

    # Ciclos
    waiting = (RUN_STATUS_WAITING_INPUT, RUN_STATUS_WAITING_APPROVAL, RUN_STATUS_PENDING_CLOSE, RUN_STATUS_ESCALATED)
    runs = (db.query(AgentRun).filter(AgentRun.agent_id.in_(ids), AgentRun.updated_at >= since)
            .order_by(AgentRun.updated_at.desc()).limit(400).all())
    active = (db.query(AgentRun).filter(AgentRun.agent_id.in_(ids),
                                        AgentRun.status.in_((RUN_STATUS_RUNNING, RUN_STATUS_SLEEPING, *waiting))).limit(200).all())
    seen: set[str] = set()
    pend_approvals = {}
    run_ids = [r.id for r in runs + active]
    if run_ids:
        for ap in db.query(AgentRunApproval).filter(AgentRunApproval.run_id.in_(run_ids),
                                                     AgentRunApproval.status == "pending").all():
            pend_approvals.setdefault(str(ap.run_id), []).append(ap.title)
    labels = {RUN_STATUS_WAITING_INPUT: "pide datos", RUN_STATUS_WAITING_APPROVAL: "pide aprobación",
              RUN_STATUS_PENDING_CLOSE: "propone cerrar", RUN_STATUS_ESCALATED: "escalado"}
    for r in runs + active:
        if str(r.id) in seen:
            continue
        seen.add(str(r.id))
        a = by_id.get(str(r.agent_id))
        if a is None:
            continue
        refs = _refs(pattern, r.summary, r.correlation_id, r.waiting_on)
        link = {"tipo": "ciclo", "id": str(r.id)}
        titulo = r.summary or "Ciclo de trabajo"
        if r.status == RUN_STATUS_RUNNING:
            add(a, "ciclo", "en_ejecucion", titulo, r.updated_at, refs, link)
        elif r.status in waiting:
            aps = pend_approvals.get(str(r.id)) or []
            add(a, "ciclo", "bloqueado", aps[0] if aps else titulo, r.updated_at, refs, link,
                motivo=f"Espera a una persona: {labels[r.status]}", espera_persona=True)
        elif r.status in (RUN_STATUS_SLEEPING, RUN_STATUS_PAUSED):
            add(a, "ciclo", "pendiente", titulo, r.updated_at, refs, link,
                motivo="En espera programada" if r.status == RUN_STATUS_SLEEPING else "Detenido")
        elif r.status == RUN_STATUS_FAILED and (r.finished_at or r.updated_at) >= now - timedelta(hours=24):
            add(a, "ciclo", "bloqueado", titulo, r.finished_at or r.updated_at, refs, link,
                motivo=f"Ciclo fallido: {(r.last_error or '')[:160]}")
        elif r.status == RUN_STATUS_COMPLETED:
            add(a, "ciclo", "hecho", titulo, r.finished_at or r.updated_at, refs, link)

    # Mensajes del bus dirigidos a los agentes del proceso
    msgs = (db.query(BusMessage).filter(BusMessage.updated_at >= since).order_by(BusMessage.updated_at.desc())
            .limit(800).all())
    open_msgs = db.query(BusMessage).filter(BusMessage.status.in_(("pendiente_aprobacion", "retenido", "en_cola",
                                                                   "entregando", "error"))).limit(400).all()
    seen = set()
    for m in msgs + open_msgs:
        if str(m.id) in seen:
            continue
        seen.add(str(m.id))
        refs = _refs(pattern, m.subject, m.body[:600] if m.body else None, m.data)
        titulo = f"{m.code} · {m.subject or (m.body or '')[:120]}"
        link = {"tipo": "mensaje", "id": str(m.id), "codigo": m.code}
        for d in m.deliveries or []:
            a = by_slug.get(d.get("agente"))
            if a is None:
                continue
            est = d.get("estado")
            if m.status == "pendiente_aprobacion":
                add(a, "mensaje", "bloqueado", titulo, m.updated_at, refs, link,
                    motivo=f"Canal «{m.channel}» con aprobación: espera a una persona", espera_persona=True)
            elif m.status == "retenido":
                add(a, "mensaje", "bloqueado", titulo, m.updated_at, refs, link,
                    motivo=f"Retenido: {m.held_reason or 'por una persona o un guardarraíl'}", espera_persona=True)
            elif m.status == "error" or est == "error":
                add(a, "mensaje", "bloqueado", titulo, m.updated_at, refs, link, motivo=f"Error de entrega: {(d.get('error') or '')[:140]}")
            elif m.status == "entregando" and est == "pendiente":
                add(a, "mensaje", "en_ejecucion", titulo, m.updated_at, refs, link)
            elif est == "pendiente" and m.status in ("en_cola", "entregando"):
                add(a, "mensaje", "pendiente", titulo, m.created_at, refs, link)
            elif est in ("hecho", "entregado", "ok") or m.status == "entregado":
                add(a, "mensaje", "hecho", titulo, m.delivered_at or m.updated_at, refs, link)

    # Avisos abiertos de los agentes (problemas, fallos, dudas sin responder, acciones)
    notices = (db.query(AgentNotice).filter(AgentNotice.agent_id.in_(ids), AgentNotice.resolved_at.is_(None),
                                            AgentNotice.archived_at.is_(None), AgentNotice.created_at >= since)
               .order_by(AgentNotice.created_at.desc()).limit(300).all())
    for n in notices:
        a = by_id.get(str(n.agent_id))
        if a is None:
            continue
        needs = n.kind in ("problema", "fallo") or (n.kind in ("duda", "accion") and n.requires_reply and not n.reply)
        if not needs:
            continue
        add(a, "aviso", "bloqueado", n.title, n.created_at, _refs(pattern, n.title, n.body), {"tipo": "aviso", "id": str(n.id)},
            motivo={"problema": "Problema", "fallo": "Fallo", "duda": "Duda sin responder", "accion": "Acción pendiente"}[n.kind],
            espera_persona=n.kind in ("duda", "accion"))

    # Consultas (conversaciones, tareas programadas y entregas del bus)
    sessions = (db.query(ConversationSession).filter(ConversationSession.agent_id.in_(ids),
                                                    ConversationSession.updated_at >= since)
                .order_by(ConversationSession.updated_at.desc()).limit(400).all())
    for s in sessions:
        a = by_id.get(str(s.agent_id))
        if a is None:
            continue
        fase = "en_ejecucion" if s.updated_at >= now - timedelta(minutes=3) else "hecho"
        add(a, "consulta", fase, "Consulta o tarea", s.updated_at, [], {"tipo": "consulta", "id": str(s.id)})

    # Tareas programadas con error
    for st in db.query(AgentScheduleState).filter(AgentScheduleState.agent_id.in_(ids),
                                                  AgentScheduleState.last_status == "error").all():
        a = by_id.get(str(st.agent_id))
        if a is None or not st.last_run_at or st.last_run_at < now - timedelta(hours=48):
            continue
        add(a, "programada", "bloqueado", f"Tarea {st.trigger_id}", st.last_run_at, [], {"tipo": "programada", "id": st.trigger_id},
            motivo=f"Tarea programada con error: {(st.last_error or '')[:140]}")

    # Encargos de expedientes
    for cs in (db.query(CaseStep).filter(CaseStep.assignee_agent_id.in_(ids), CaseStep.updated_at >= since)
               .limit(300).all()):
        a = by_id.get(str(cs.assignee_agent_id))
        if a is None:
            continue
        fase = {STEP_RUNNING: "en_ejecucion", STEP_PENDING: "pendiente", STEP_REVIEW: "bloqueado", STEP_DONE: "hecho"}.get(cs.status)
        if fase:
            add(a, "encargo", fase, cs.request[:160], cs.updated_at, _refs(pattern, cs.request), {"tipo": "expediente", "id": str(cs.case_id)},
                motivo="Resultado pendiente de revisión" if cs.status == STEP_REVIEW else None,
                espera_persona=cs.status == STEP_REVIEW)
    return out


# ─────────────────────────── ensamblado ───────────────────────────


def _supervised_agents(positions: Iterable[OrgPosition]) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for p in positions:
        for r in p.responsibilities or []:
            if r.get("agent_id"):
                out.setdefault(str(p.id), set()).add(str(r["agent_id"]))
    return out


def build_live(db: Session, user: Any, process_id: str, *, days: int = 7, refresh: bool = False) -> dict[str, Any]:
    from fastapi import HTTPException

    from app.services.agent_panel import build_panel
    from app.services.org_service import _step_agent_id

    proc = db.get(OrgProcess, process_id)
    if proc is None:
        raise HTTPException(status_code=404, detail="Proceso no encontrado")
    days = max(1, min(int(days or 7), 90))
    now = datetime.utcnow()
    since = now - timedelta(days=days)
    cfg = proc.tracking or {}
    pattern = re.compile(cfg.get("ref_regex") or DEFAULT_REF)
    steps = list(proc.steps)
    lanes = proc.lanes or []
    lane_by_key = {l["key"]: l for l in lanes}
    order = {s.key: i for i, s in enumerate(steps)}

    agent_of_step = {s.key: _step_agent_id(s, lane_by_key) for s in steps}
    agent_ids = {a for a in agent_of_step.values() if a}
    agents = db.query(Agent).filter(Agent.id.in_(agent_ids)).all() if agent_ids else []
    agents_by_id = {str(a.id): a for a in agents}
    steps_of_agent: dict[str, list[str]] = {}
    for k, aid in agent_of_step.items():
        if aid:
            steps_of_agent.setdefault(agents_by_id[str(aid)].slug if str(aid) in agents_by_id else "", []).append(k)

    # Código de actor de cada carril (DW-03, HUM-04) para casar el «Responsable actual»
    positions = db.query(OrgPosition).all()
    pos_by_id = {str(p.id): p for p in positions}
    lane_actor: dict[str, str] = {}
    for l in lanes:
        code = ""
        if l.get("agent_id") and str(l["agent_id"]) in agents_by_id:
            code = (re.findall(r"DW-\d\d", agents_by_id[str(l["agent_id"])].name) or [""])[0]
        elif l.get("position_id") and str(l["position_id"]) in pos_by_id:
            code = pos_by_id[str(l["position_id"])].code
        code = code or (l["key"].upper() if re.match(r"^(dw|hum)-\d\d$", l["key"]) else "")
        lane_actor[l["key"]] = code

    # Panel de agentes (estado de cada uno)
    panel = build_panel(db, user)
    panel_by_slug = {a["slug"]: a for a in panel["agentes"]}

    # Instancias
    src = _read_tracking_source(db, proc, refresh) if cfg.get("fuente") else {"configurado": False}
    items = place_instances(src.get("registros") or [], cfg, steps, lane_actor, now) if src.get("configurado") else []

    activity = _activity(db, agents, since, pattern)

    # Paso de cada actividad: el del agente; si tiene varios, el de la instancia referida
    item_by_ref = {i["ref"]: i for i in items}
    for act in activity:
        cands = steps_of_agent.get(act["agente"]) or []
        paso = cands[0] if cands else None
        for r in act["refs"]:
            it = item_by_ref.get(r)
            if it and it["paso"] in cands:
                paso = it["paso"]
                break
        act["paso"] = paso
        if act["fase"] == "en_ejecucion":
            for r in act["refs"]:
                it = item_by_ref.get(r)
                if it and it["paso"] == paso and it["fase"] == "pendiente":
                    it["fase"] = "en_ejecucion"

    # Sin seguimiento: instancias deducidas de las referencias del trabajo
    if not src.get("configurado"):
        seen: dict[str, dict[str, Any]] = {}
        for act in sorted(activity, key=lambda x: x["desde"] or ""):
            for r in act["refs"]:
                it = seen.setdefault(r, {"ref": r, "titulo": act["titulo"], "estado": None, "paso": None, "fase": "pendiente",
                                         "motivo": None, "responsable": None, "actualizado": None, "horas_sin_cambio": None,
                                         "fecha": None, "fuente": "actividad"})
                if act["paso"]:
                    it["paso"] = act["paso"]
                    it["responsable"] = act["agente"]
                it["fase"] = act["fase"] if act["fase"] != "hecho" else "pendiente"
                it["motivo"] = act["motivo"]
                it["actualizado"] = act["desde"]
        items = list(seen.values())

    # Agregado por paso
    sup = _supervised_agents(positions)
    agent_slug_by_id = {str(a.id): a.slug for a in agents}
    pasos: dict[str, dict[str, Any]] = {}
    for s in steps:
        aid = agent_of_step.get(s.key)
        slug = agent_slug_by_id.get(str(aid)) if aid else None
        lane = lane_by_key.get(s.lane_key or "", {})
        acts = [a for a in activity if a["paso"] == s.key]
        here = [i for i in items if i["paso"] == s.key and i["fase"] not in ("hecho", "descartado")]
        passed = [i for i in items if i["paso"] and i["fase"] != "descartado"
                  and (order.get(i["paso"], -1) > order[s.key]
                       or (i["fase"] == "hecho" and order.get(i["paso"], -1) >= order[s.key]))]
        bloqueos = [{"origen": a["tipo"], "titulo": a["titulo"], "motivo": a["motivo"], "desde": a["desde"],
                     "enlace": a["enlace"], "refs": a["refs"], "espera_persona": a["espera_persona"]}
                    for a in acts if a["fase"] == "bloqueado"]
        bloqueos += [{"origen": "instancia", "titulo": f"{i['ref']} · {i['titulo']}".strip(" ·"), "motivo": i["motivo"],
                      "desde": i["actualizado"], "enlace": None, "refs": [i["ref"]], "espera_persona": False}
                     for i in here if i["fase"] == "bloqueado"]
        # Pasos humanos: esperas a una persona de los agentes que supervisa ese puesto
        if lane.get("kind") == "humano" and lane.get("position_id"):
            supervised = {agent_slug_by_id.get(x) for x in sup.get(str(lane["position_id"]), set())}
            for a in activity:
                if a["espera_persona"] and a["agente"] in supervised and s.kind in ("aprobacion", "tarea", "decision"):
                    bloqueos.append({"origen": "persona", "titulo": a["titulo"], "motivo": f"{a['agente']}: {a['motivo']}",
                                     "desde": a["desde"], "enlace": a["enlace"], "refs": a["refs"], "espera_persona": True})
        c = {
            "ejecutadas": sum(1 for a in acts if a["fase"] == "hecho"),
            "en_ejecucion": sum(1 for a in acts if a["fase"] == "en_ejecucion") + sum(1 for i in here if i["fase"] == "en_ejecucion"),
            "pendientes": sum(1 for a in acts if a["fase"] == "pendiente") + sum(1 for i in here if i["fase"] == "pendiente"),
            "bloqueadas": len(bloqueos),
            "instancias": len(here),
            "instancias_pasadas": len(passed),
        }
        if c["bloqueadas"]:
            estado = "bloqueado"
        elif c["en_ejecucion"]:
            estado = "en_ejecucion"
        elif c["pendientes"]:
            estado = "pendiente"
        elif c["ejecutadas"] or c["instancias_pasadas"]:
            estado = "hecho"
        else:
            estado = "inactivo"
        ag = panel_by_slug.get(slug or "")
        pasos[s.key] = {
            "estado": estado,
            "contadores": c,
            "agente": {"slug": slug, "nombre": ag["nombre"] if ag else None, "estado": ag["estado"] if ag else None,
                       "sonny": (ag.get("sonny") if ag else None) or slug,
                       "tokens_hoy": ag["tokens_hoy"] if ag else 0, "ultima_actividad": ag["ultima_actividad"] if ag else None}
            if slug else None,
            "instancias": [i["ref"] for i in sorted(here, key=lambda x: FASES.index(x["fase"]) if x["fase"] in FASES else 9)],
            "bloqueos": sorted(bloqueos, key=lambda b: b["desde"] or "", reverse=True)[:30],
            "actividad": sorted([a for a in acts if a["fase"] != "bloqueado"], key=lambda a: a["desde"] or "", reverse=True)[:25],
        }

    carriles = {}
    for l in lanes:
        slug = agent_slug_by_id.get(str(l.get("agent_id"))) if l.get("agent_id") else None
        ag = panel_by_slug.get(slug or "")
        carriles[l["key"]] = {"actor": lane_actor.get(l["key"]) or None, "agente_estado": ag["estado"] if ag else None,
                             "agente_sonny": (ag.get("sonny") if ag else None) or slug}

    activos = [i for i in items if i["fase"] not in ("hecho", "descartado")]
    cuello = None
    if pasos:
        k, v = max(pasos.items(), key=lambda kv: (kv[1]["contadores"]["bloqueadas"] * 2 + kv[1]["contadores"]["instancias"],
                                                  -order[kv[0]]))
        if v["contadores"]["bloqueadas"] or v["contadores"]["instancias"]:
            cuello = k
    hechas_ventana = [i for i in items if i["fase"] == "hecho" and i["actualizado"] and i["actualizado"] >= _iso(since)]
    return {
        "proceso": str(proc.id),
        "generado": _iso(now),
        "ventana_dias": days,
        "seguimiento": {k: v for k, v in src.items() if k != "registros"} | {"total": len(src.get("registros") or [])}
        if src.get("configurado") else {"configurado": False},
        "pasos": pasos,
        "carriles": carriles,
        "instancias": sorted(items, key=lambda i: (order.get(i["paso"] or "", 999), i["ref"])),
        "totales": {
            "instancias_activas": len(activos),
            "en_ejecucion": sum(1 for i in activos if i["fase"] == "en_ejecucion")
            + sum(1 for p in pasos.values() for a in p["actividad"] if a["fase"] == "en_ejecucion" and not a["refs"]),
            "pendientes": sum(1 for i in activos if i["fase"] == "pendiente"),
            "bloqueadas": sum(1 for i in activos if i["fase"] == "bloqueado"),
            "bloqueos": sum(p["contadores"]["bloqueadas"] for p in pasos.values()),
            "ejecutadas": sum(p["contadores"]["ejecutadas"] for p in pasos.values()),
            "terminadas_ventana": len(hechas_ventana),
            "cuello_de_botella": cuello,
            "agentes_trabajando": sum(1 for c in carriles.values() if c["agente_estado"] == "trabajando"),
            "agentes_esperando_persona": sum(1 for c in carriles.values() if c["agente_estado"] == "esperando_persona"),
        },
    }
