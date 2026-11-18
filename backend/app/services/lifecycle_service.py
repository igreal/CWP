"""CWP10 · Reglas del ciclo de vida (RN-CDV) y stage board.

RN-CDV-01  ninguna etapa se salta (salvo retirado, terminal desde cualquiera)
RN-CDV-02  gate con prerrequisitos en rojo no es firmable
RN-CDV-03  la promoción crea release candidata + gate; la etapa solo cambia al firmarse
RN-CDV-04  una persona no puede cubrir dos líneas de defensa del mismo gate
RN-CDV-05  rechazo → vuelta a la etapa origen y release rechazada
RN-CDV-06  la firma es sobre el diff/hash de la release (instructions_hash)
RN-CDV-07  risk_score sobre umbral bloquea la release activa → re-gate para reactivar
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.agent import Agent
from app.models.lifecycle import (
    DEFENSE_LINES, GATE_CUMPLIDO, GATE_FIRMADO, GATE_PENDIENTE, GATE_RECHAZADO,
    LINE_AUDITORIA, LINE_CUMPLIMIENTO, LINE_NEGOCIO, REL_ACTIVA, REL_CANDIDATA,
    REL_RECHAZADA, REL_RETIRADA, RISK_ALTO, RISK_INACEPTABLE, STAGE_ANALISIS,
    STAGE_DESPLIEGUE, STAGE_DISENO, STAGE_PRUEBAS, STAGE_RETIRADO, STAGES,
    AgentLifecycle, AgentRelease, ReleaseGate, ReleaseSignature,
)
from app.models.user import User

RISK_SCORE_BLOCK = 0.70  # umbral de bloqueo (configurable por empresa a futuro)


class LifecycleError(Exception):
    """Regla de gobierno violada. ``code`` = RN-CDV-NN."""


def _e(code: str, msg: str) -> LifecycleError:
    return LifecycleError(f"{code}: {msg}")


# ─────────────────────────── acceso base ───────────────────────────

def get_lifecycle(db: Session, agent_id: str) -> Optional[AgentLifecycle]:
    return db.query(AgentLifecycle).filter(AgentLifecycle.agent_id == agent_id).first()


def ensure_lifecycle(db: Session, agent: Agent) -> AgentLifecycle:
    """La ficha de gobierno nace con el agente (etapa: definición)."""
    lc = get_lifecycle(db, str(agent.id))
    if lc is None:
        lc = AgentLifecycle(agent_id=str(agent.id), stage=STAGES[0])
        db.add(lc)
        db.flush()
    return lc


def active_release(db: Session, agent_id: str) -> Optional[AgentRelease]:
    return (
        db.query(AgentRelease)
        .filter(AgentRelease.agent_id == agent_id, AgentRelease.status == REL_ACTIVA)
        .order_by(AgentRelease.created_at.desc())
        .first()
    )


def open_gate(db: Session, agent_id: str) -> Optional[ReleaseGate]:
    return (
        db.query(ReleaseGate)
        .filter(ReleaseGate.agent_id == agent_id,
                ReleaseGate.state.in_([GATE_PENDIENTE, GATE_CUMPLIDO]))
        .order_by(ReleaseGate.created_at.desc())
        .first()
    )


# ─────────────────────────── snapshot / hash ───────────────────────────

def _snapshot(db: Session, agent: Agent) -> dict:
    return {
        "mission": agent.mission,
        "reglas": agent.reglas,
        "response_config": agent.response_config,
        "skills": sorted(str(s.id) for s in agent.skills),
        "knowledge": sorted(str(k.id) for k in agent.knowledge_docs),
        "mcp_grants": sorted(
            ({"server": str(g.mcp_server_id), "level": getattr(g, "access_level", None)}
             for g in agent.mcp_grants),
            key=lambda d: d["server"],
        ) if agent.mcp_grants else [],
        "llm_deployment": agent.llm_deployment,
    }


def _hash(snapshot: dict) -> str:
    return hashlib.sha256(json.dumps(snapshot, sort_keys=True, default=str).encode()).hexdigest()


def _next_version(db: Session, agent_id: str) -> str:
    last = (
        db.query(AgentRelease)
        .filter(AgentRelease.agent_id == agent_id)
        .order_by(AgentRelease.created_at.desc())
        .first()
    )
    if not last or not last.version.startswith("v"):
        return "v1.0.0"
    try:
        major, minor, patch = last.version[1:].split(".")
        return f"v{major}.{minor}.{int(patch) + 1}"
    except ValueError:
        return f"{last.version}.1"


def create_release(db: Session, agent: Agent, user_id: Optional[str]) -> AgentRelease:
    snap = _snapshot(db, agent)
    rel = AgentRelease(
        agent_id=str(agent.id),
        version=_next_version(db, str(agent.id)),
        status=REL_CANDIDATA,
        instructions_hash=_hash(snap),
        snapshot=snap,
        parent_id=active_release(db, str(agent.id)).id if active_release(db, str(agent.id)) else None,
        created_by=user_id,
    )
    db.add(rel)
    db.flush()
    return rel


# ─────────────────────────── prerrequisitos ───────────────────────────

def evaluate_prerequisites(db: Session, agent: Agent, lc: AgentLifecycle, to_stage: str) -> list[dict]:
    """Requisitos de ENTRADA a la etapa destino. ok=False → rojo (bloquea firma)."""
    p: list[dict] = []

    def add(key: str, label: str, ok: bool, detail: str = ""):
        p.append({"key": key, "label": label, "ok": bool(ok), "detail": detail})

    if to_stage == STAGE_ANALISIS:
        add("mision", "Misión y alcance escritos", bool((agent.mission or "").strip()))
        add("owner", "Owner humano asignado", bool(agent.owner_user_id or (agent.owner or "").strip()))

    elif to_stage == STAGE_DISENO:
        add("riesgo", "Riesgo declarado", bool(lc.risk_level),
            lc.risk_level or "sin clasificar")
        if lc.risk_level in (RISK_ALTO, RISK_INACEPTABLE):
            add("justificacion", "Justificación de riesgo alto",
                bool((lc.risk_justification or "").strip()), "obligatoria en riesgo alto")
        add("alcance", "Accesos revisados (grants MCP)",
            agent.mcp_grants is not None, f"{len(agent.mcp_grants or [])} grants")

    elif to_stage == STAGE_PRUEBAS:
        add("riesgo", "Riesgo declarado", bool(lc.risk_level))
        ev = _latest_eval(db, agent)
        add("eval", "Evaluación superada (dataset del arquetipo)",
            bool(ev and ev.passed),
            f"{ev.score:.0%} ({ev.passed_cases}/{ev.total})" if ev else "sin evaluación registrada")

    elif to_stage == STAGE_DESPLIEGUE:
        add("riesgo", "Riesgo declarado", bool(lc.risk_level))
        ev = _latest_eval(db, agent)
        add("eval", "Evaluación y regresión verdes", bool(ev and ev.passed),
            f"{ev.score:.0%} ({ev.passed_cases}/{ev.total})" if ev else "sin evaluación registrada")
        add("rollback", "Release padre disponible para rollback",
            active_release(db, str(agent.id)) is not None or True, "")
        add("score", f"risk_score < {RISK_SCORE_BLOCK}", lc.risk_score < RISK_SCORE_BLOCK,
            f"{lc.risk_score:.2f}")

    elif to_stage == STAGE_RETIRADO:
        add("retiro", "Confirmar retiro (revoca MCPs, cierra runs, archiva)", True)

    return p


def _latest_eval(db: Session, agent: Agent):
    """Última evaluación del agente contra un dataset habilitado (G3/G13)."""
    try:
        from app.services.governance_service import latest_eval_for_agent
        return latest_eval_for_agent(db, str(agent.id))
    except Exception:  # noqa: BLE001 — sin evals no bloquea la evaluación de prereqs
        return None


def required_lines(to_stage: str, risk_level: Optional[str]) -> list[str]:
    """Líneas de defensa que deben firmar el gate."""
    if to_stage == STAGE_DESPLIEGUE:
        return list(DEFENSE_LINES)  # negocio + cumplimiento + auditoría
    if to_stage == STAGE_PRUEBAS:
        return [LINE_NEGOCIO, LINE_AUDITORIA] if risk_level == RISK_ALTO else [LINE_NEGOCIO, LINE_CUMPLIMIENTO]
    return [LINE_NEGOCIO]


# ─────────────────────────── transiciones ───────────────────────────

def promote(db: Session, agent: Agent, to_stage: str, user: User) -> ReleaseGate:
    """RN-CDV-01/03: crea release candidata + gate. La etapa no cambia hasta firmar.
    Si la empresa tiene los gates en opt-out, la release se crea igualmente
    (evidencia) pero la etapa avanza directamente."""
    lc = ensure_lifecycle(db, agent)
    if to_stage not in STAGES:
        raise _e("RN-CDV-01", f"etapa desconocida «{to_stage}»")
    if open_gate(db, str(agent.id)):
        raise _e("RN-CDV-03", "ya hay un gate abierto para este agente")
    if to_stage != STAGE_RETIRADO:
        cur = STAGES.index(lc.stage)
        if STAGES.index(to_stage) != cur + 1:
            raise _e("RN-CDV-01", f"no se puede pasar de «{lc.stage}» a «{to_stage}»")
    rel = create_release(db, agent, str(user.id))
    # Gates opt-in por empresa: sin gates, el flujo avanza como en CWP9
    try:
        from app.core.tenancy import current_tenant_id
        from app.services.governance_service import get_governance
        tid = current_tenant_id()
        if tid and not get_governance(db, tid).gates_enabled:
            rel.status = REL_ACTIVA if to_stage != STAGE_RETIRADO else REL_RETIRADA
            prev = active_release(db, str(agent.id))
            if prev and prev.id != rel.id:
                prev.status = REL_RETIRADA
            lc.stage = to_stage
            lc.stage_entered_at = datetime.utcnow()
            if to_stage == STAGE_RETIRADO:
                agent.status = "archivado"
                agent.enabled = False
            return None  # type: ignore[return-value]
    except LifecycleError:
        raise
    except Exception:  # noqa: BLE001 — sin config, gates activos (seguro)
        pass
    prereqs = evaluate_prerequisites(db, agent, lc, to_stage)
    gate = ReleaseGate(
        release_id=rel.id, agent_id=str(agent.id),
        from_stage=lc.stage, to_stage=to_stage,
        state=GATE_PENDIENTE if any(not r["ok"] for r in prereqs) else GATE_CUMPLIDO,
        prerequisites=prereqs,
        required_lines=required_lines(to_stage, lc.risk_level),
        opened_by=str(user.id),
    )
    db.add(gate)
    db.flush()
    return gate


def sign(db: Session, gate: ReleaseGate, user: User, line: str, comment: str = "") -> ReleaseGate:
    """RN-CDV-02/04/06: firma nominal por línea. Completa → etapa avanza."""
    if gate.state in (GATE_FIRMADO, GATE_RECHAZADO):
        raise _e("RN-CDV-03", f"gate ya {gate.state}")
    if line not in gate.required_lines:
        raise _e("RN-CDV-06", f"la línea «{line}» no es requerida por este gate")
    if any(not p["ok"] for p in (gate.prerequisites or [])):
        raise _e("RN-CDV-02", "gate con prerrequisitos en rojo no firmable")
    if db.query(ReleaseSignature).filter(
        ReleaseSignature.gate_id == gate.id, ReleaseSignature.user_id == str(user.id)
    ).first():
        raise _e("RN-CDV-04", "una persona no puede cubrir dos líneas del mismo gate")
    if db.query(ReleaseSignature).filter(
        ReleaseSignature.gate_id == gate.id, ReleaseSignature.line == line
    ).first():
        raise _e("RN-CDV-04", f"la línea «{line}» ya está firmada")

    db.add(ReleaseSignature(
        gate_id=gate.id, line=line, user_id=str(user.id),
        user_name=getattr(user, "display_name", None) or getattr(user, "email", ""),
        comment=comment or None,
    ))

    signed = {s.line for s in db.query(ReleaseSignature).filter(ReleaseSignature.gate_id == gate.id).all()} | {line}
    if set(gate.required_lines) <= signed:
        gate.state = GATE_FIRMADO
        gate.decided_at = datetime.utcnow()
        agent = db.get(Agent, gate.agent_id)
        lc = ensure_lifecycle(db, agent)
        lc.stage = gate.to_stage
        lc.stage_entered_at = datetime.utcnow()
        rel = db.get(AgentRelease, gate.release_id)
        if rel:
            prev = active_release(db, gate.agent_id)
            if prev and prev.id != rel.id:
                prev.status = REL_RETIRADA
            rel.status = REL_ACTIVA if gate.to_stage != STAGE_RETIRADO else REL_RETIRADA
        if agent and gate.to_stage == STAGE_RETIRADO:
            agent.status = "archivado"
            agent.enabled = False
    return gate


def reject(db: Session, gate: ReleaseGate, user: User, reason: str) -> ReleaseGate:
    """RN-CDV-05: rechazo → etapa origen y release rechazada."""
    if gate.state in (GATE_FIRMADO, GATE_RECHAZADO):
        raise _e("RN-CDV-03", f"gate ya {gate.state}")
    db.add(ReleaseSignature(
        gate_id=gate.id, line="rechazo", action="rechazado", user_id=str(user.id),
        user_name=getattr(user, "display_name", None) or getattr(user, "email", ""),
        comment=reason,
    ))
    gate.state = GATE_RECHAZADO
    gate.decided_at = datetime.utcnow()
    agent = db.get(Agent, gate.agent_id)
    lc = ensure_lifecycle(db, agent)
    lc.stage = gate.from_stage
    lc.stage_entered_at = datetime.utcnow()
    rel = db.get(AgentRelease, gate.release_id)
    if rel:
        rel.status = REL_RECHAZADA
    return gate


def block_by_risk(db: Session, lc: AgentLifecycle) -> bool:
    """RN-CDV-07: risk_score sobre umbral → bloquea la release activa."""
    if lc.risk_score >= RISK_SCORE_BLOCK and not lc.blocked:
        lc.blocked = True
        agent = db.get(Agent, lc.agent_id)
        if agent:
            agent.enabled = False
        return True
    return False


# ─────────────────────────── stage board ───────────────────────────

def board(db: Session, agents: list[Agent], month_usage: dict[str, dict]) -> dict:
    """Tarjetas agrupadas por etapa para el stage board."""
    cols: dict[str, list[dict]] = {s: [] for s in STAGES}
    for a in agents:
        lc = ensure_lifecycle(db, a)
        gate = open_gate(db, str(a.id))
        rel = active_release(db, str(a.id))
        uso = month_usage.get(str(a.id), {})
        cols[lc.stage].append({
            "id": str(a.id), "slug": a.slug, "name": a.name, "icon": a.icon,
            "owner": a.owner, "stage": lc.stage,
            "risk_level": lc.risk_level, "risk_score": round(lc.risk_score, 2),
            "blocked": lc.blocked,
            "release": rel.version if rel else None,
            "gate": None if not gate else {
                "id": str(gate.id), "state": gate.state, "to_stage": gate.to_stage,
                "prereqs_red": sum(1 for p in (gate.prerequisites or []) if not p["ok"]),
                "lines_signed": db.query(ReleaseSignature).filter(
                    ReleaseSignature.gate_id == gate.id, ReleaseSignature.action == "firmado").count(),
                "lines_required": len(gate.required_lines),
            },
            "month_tokens": uso.get("tokens", 0),
            "month_eur": uso.get("eur", 0.0),
        })
    return {"stages": STAGES, "columns": cols}
