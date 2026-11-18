"""CWP 3.2 · Panel de agentes de Mi inbox: qué está corriendo, qué espera a una persona y qué está libre.

Junta en una sola lectura los cuatro sitios donde trabaja un agente:
ciclos (``agent_runs``), encargos de expedientes (``case_steps``), entregas del bus
(``agent_bus_messages``) y consultas de chat recientes (``conversation_sessions``).
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.agent import Agent
from app.models.agent_run import (
    RUN_STATUS_ESCALATED,
    RUN_STATUS_PAUSED,
    RUN_STATUS_PENDING_CLOSE,
    RUN_STATUS_RUNNING,
    RUN_STATUS_SLEEPING,
    RUN_STATUS_WAITING_APPROVAL,
    RUN_STATUS_WAITING_INPUT,
    AgentRun,
)
from app.models.user import User
from app.services.sonny import sonny_seed

WAITING_HUMAN = (RUN_STATUS_WAITING_INPUT, RUN_STATUS_WAITING_APPROVAL, RUN_STATUS_PENDING_CLOSE,
                 RUN_STATUS_ESCALATED)
RUN_LABEL = {
    RUN_STATUS_RUNNING: "trabajando",
    RUN_STATUS_WAITING_INPUT: "pide datos",
    RUN_STATUS_WAITING_APPROVAL: "pide aprobación",
    RUN_STATUS_PENDING_CLOSE: "propone cerrar",
    RUN_STATUS_ESCALATED: "escalado",
    RUN_STATUS_SLEEPING: "en espera programada",
    RUN_STATUS_PAUSED: "detenido",
}


def _iso(d: datetime | None) -> str | None:
    return d.isoformat() + "Z" if d else None


def build_panel(db: Session, user: User) -> dict[str, Any]:
    from app.models.case import STEP_PENDING, STEP_RUNNING, Case, CaseStep
    from app.models.conversation import ConversationSession
    from app.models.llm_usage import LlmUsageEvent
    from app.services import agent_bus as BUS
    from app.services.agent_catalog_service import STATUS_ARCHIVED
    from app.services.agent_run_engine import agent_is_executable
    from app.services.inbox_helpers import agent_accessible_by_user

    agents = (
        db.query(Agent).filter(Agent.status != STATUS_ARCHIVED).order_by(Agent.name).all()
    )
    agents = [a for a in agents if agent_accessible_by_user(a, user, db)]
    ids = [a.id for a in agents]
    by_id = {str(a.id): a for a in agents}
    now = datetime.utcnow()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)

    runs = (
        db.query(AgentRun)
        .filter(AgentRun.agent_id.in_(ids), AgentRun.status.in_(tuple(RUN_LABEL)))
        .order_by(AgentRun.updated_at.desc())
        .limit(300)
        .all()
        if ids else []
    )
    steps = (
        db.query(CaseStep)
        .filter(CaseStep.assignee_agent_id.in_(ids), CaseStep.status.in_((STEP_RUNNING, STEP_PENDING)))
        .order_by(CaseStep.updated_at.desc())
        .limit(200)
        .all()
        if ids else []
    )
    bus_counts = BUS.agent_queue_counts(db)
    delivering = db.query(BUS.BusMessage).filter(BUS.BusMessage.status == BUS.MSG_DELIVERING).limit(50).all()
    usage = dict(
        (str(r[0]), (int(r[1] or 0), float(r[2] or 0), r[3]))
        for r in (
            db.query(LlmUsageEvent.agent_id, func.sum(LlmUsageEvent.total_tokens),
                     func.sum(LlmUsageEvent.estimated_cost), func.max(LlmUsageEvent.created_at))
            .filter(LlmUsageEvent.agent_id.in_(ids), LlmUsageEvent.created_at >= today)
            .group_by(LlmUsageEvent.agent_id)
            .all()
            if ids else []
        )
    )
    recent_chats = dict(
        (str(r[0]), r[1])
        for r in (
            db.query(ConversationSession.agent_id, func.max(ConversationSession.updated_at))
            .filter(ConversationSession.agent_id.in_(ids), ConversationSession.updated_at >= now - timedelta(minutes=3))
            .group_by(ConversationSession.agent_id)
            .all()
            if ids and hasattr(ConversationSession, "updated_at") else []
        )
    )

    from app.services.agent_health import agent_health

    health = agent_health(db, ids)

    jobs: list[dict[str, Any]] = []
    per: dict[str, dict[str, Any]] = {
        str(a.id): {"ciclos_activos": 0, "esperando_persona": 0, "en_espera": 0, "encargos": 0,
                    "encargos_trabajando": 0, "mensajes_en_cola": 0, "mensajes_procesando": 0}
        for a in agents
    }
    for r in runs:
        aid = str(r.agent_id)
        p = per.get(aid)
        if p is None:
            continue
        if r.status == RUN_STATUS_RUNNING:
            p["ciclos_activos"] += 1
        elif r.status in WAITING_HUMAN:
            p["esperando_persona"] += 1
        elif r.status == RUN_STATUS_SLEEPING:
            p["en_espera"] += 1
        a = by_id[aid]
        jobs.append({
            "tipo": "ciclo", "id": str(r.id), "agente": a.slug, "agente_nombre": a.name, "icono": a.icon, "sonny": sonny_seed(a),
            "titulo": (r.summary or "Ciclo de trabajo")[:160], "estado": r.status, "estado_label": RUN_LABEL[r.status],
            "espera_persona": r.status in WAITING_HUMAN, "desde": _iso(r.updated_at),
            "reanuda": _iso(r.wake_at) if r.status == RUN_STATUS_SLEEPING else None,
            "modo_prueba": bool(r.dry_run), "correlation_id": r.correlation_id,
        })
    for s in steps:
        aid = str(s.assignee_agent_id)
        p = per.get(aid)
        if p is None:
            continue
        p["encargos"] += 1
        if s.status == STEP_RUNNING:
            p["encargos_trabajando"] += 1
            a = by_id[aid]
            case = db.get(Case, s.case_id)
            jobs.append({
                "tipo": "expediente", "id": str(s.case_id), "agente": a.slug, "agente_nombre": a.name,
                "icono": a.icon, "sonny": sonny_seed(a), "titulo": f"{case.code if case else ''} · {s.request[:140]}",
                "estado": "en_curso", "estado_label": "atiende un encargo", "espera_persona": False,
                "desde": _iso(s.started_at or s.updated_at),
            })
    slug_to_id = {a.slug: str(a.id) for a in agents}
    for slug, c in bus_counts.items():
        aid = slug_to_id.get(slug)
        if aid:
            per[aid]["mensajes_en_cola"] = c["en_cola"]
            per[aid]["mensajes_procesando"] = c["procesando"]
    for m in delivering:
        for d in m.deliveries or []:
            aid = slug_to_id.get(d.get("agente"))
            if aid and d.get("estado") == "pendiente":
                a = by_id[aid]
                jobs.append({
                    "tipo": "mensaje", "id": str(m.id), "agente": a.slug, "agente_nombre": a.name, "icono": a.icon, "sonny": sonny_seed(a),
                    "titulo": f"{m.code} de {m.sender_label}: {(m.subject or m.body)[:120]}",
                    "estado": "entregando", "estado_label": "lee un mensaje", "espera_persona": False,
                    "desde": _iso(m.updated_at),
                })

    out_agents = []
    for a in agents:
        p = per[str(a.id)]
        tokens, cost, last = usage.get(str(a.id), (0, 0.0, None))
        h = health.get(str(a.id)) or {}
        salud = h.get("salud")
        busy = p["ciclos_activos"] or p["encargos_trabajando"] or p["mensajes_procesando"] or str(a.id) in recent_chats
        if not a.enabled:
            state = "pausado"
        elif salud == "sin_saldo":
            state = "sin_saldo"
        elif p["esperando_persona"]:
            state = "esperando_persona"
        elif busy:
            state = "trabajando"
        elif salud == "bloqueado":
            state = "bloqueado"
        elif p["en_espera"] or p["mensajes_en_cola"] or p["encargos"]:
            state = "en_cola"
        elif salud == "terminado":
            state = "terminado"
        else:
            state = "disponible"
        out_agents.append({
            "slug": a.slug, "nombre": a.name, "icono": a.icon, "sonny": sonny_seed(a), "activo": bool(a.enabled), "estado": state,
            "mision": a.mission,
            "ejecutable": agent_is_executable(a), "modo": a.mode, **p,
            "motivo": h.get("motivo") if state in ("sin_saldo", "bloqueado", "terminado") else None,
            "motivo_desde": h.get("desde") if state in ("sin_saldo", "bloqueado", "terminado") else None,
            "tokens_hoy": tokens, "coste_hoy": round(cost, 4), "ultima_actividad": _iso(last or recent_chats.get(str(a.id))),
        })
    order = {"sin_saldo": 0, "bloqueado": 1, "esperando_persona": 2, "trabajando": 3, "en_cola": 4,
             "terminado": 5, "disponible": 6, "pausado": 7}
    out_agents.sort(key=lambda x: (order.get(x["estado"], 9), x["nombre"]))
    jobs.sort(key=lambda j: j["desde"] or "", reverse=True)
    jobs.sort(key=lambda j: not j["espera_persona"])
    return {
        "agentes": out_agents,
        "trabajos": jobs[:60],
        "totales": {
            "agentes": len(out_agents),
            "trabajando": sum(1 for x in out_agents if x["estado"] == "trabajando"),
            "esperando_persona": sum(1 for x in out_agents if x["estado"] == "esperando_persona"),
            "sin_saldo": sum(1 for x in out_agents if x["estado"] == "sin_saldo"),
            "terminados": sum(1 for x in out_agents if x["estado"] == "terminado"),
            "bloqueados": sum(1 for x in out_agents if x["estado"] == "bloqueado"),
            "disponibles": sum(1 for x in out_agents if x["estado"] == "disponible"),
            "pausados": sum(1 for x in out_agents if x["estado"] == "pausado"),
            "coste_hoy": round(sum(x["coste_hoy"] for x in out_agents), 4),
            "tokens_hoy": sum(x["tokens_hoy"] for x in out_agents),
        },
    }
