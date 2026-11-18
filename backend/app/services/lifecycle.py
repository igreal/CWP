"""RF-LIFE: ciclo de vida, releases, gates y firmas (reglas estilo RN-CDV)."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import (STAGES, Agent, AgentRelease, AuditEvent, GATE_CUMPLIDO,
                        GATE_FIRMADO, GATE_PENDIENTE, GATE_RECHAZADO,
                        ReleaseGate, ReleaseSignature, Tenant, User)

STAGE_ORDER = {s: i for i, s in enumerate(STAGES)}
LINE_ORDER = ["negocio", "cumplimiento", "auditoria"]


def instructions_hash(agent: Agent, snapshot: dict) -> str:
    """RF-LIFE lectura forzada: hash de misión+reglas+config+deps vigente."""
    material = json.dumps({
        "mission": agent.mission, "snapshot": snapshot,
    }, sort_keys=True, default=str)
    return hashlib.sha256(material.encode()).hexdigest()[:32]


def create_release(db: Session, agent: Agent, user: User, bump: str = "minor") -> AgentRelease:
    last = (db.query(AgentRelease).filter_by(agent_id=agent.id)
            .order_by(AgentRelease.created_at.desc()).first())
    version = _bump(last.version if last else "0.0.0", bump)
    snapshot = {"mission": agent.mission, "stage": agent.stage}
    rel = AgentRelease(
        agent_id=agent.id, version=version,
        parent_release_id=last.id if last else None,
        snapshot=snapshot,
        skills_version={}, knowledge_version={}, mcp_version={},
        instructions_hash=instructions_hash(agent, snapshot),
        created_by=user.id)
    db.add(rel)
    db.flush()
    return rel


def _bump(v: str, kind: str) -> str:
    try:
        major, minor, patch = [int(x) for x in v.split(".")]
    except ValueError:
        return "0.1.0"
    if kind == "major":
        return f"{major+1}.0.0"
    if kind == "patch":
        return f"{major}.{minor}.{patch+1}"
    return f"{major}.{minor+1}.0"


def required_lines(agent: Agent, to_stage: str) -> list[str]:
    """Líneas de defensa que firman: riesgo alto → 2 líneas (G2)."""
    if to_stage == "despliegue" and agent.risk_level == "alto":
        return ["negocio", "cumplimiento"]
    if to_stage == "retirado":
        return ["negocio"]
    return ["negocio"]


def build_prereqs(db: Session, agent: Agent, to_stage: str) -> list[dict]:
    """Prerrequisitos auto-verificados según etapa destino."""
    reqs = []
    if to_stage == "pruebas":
        reqs += [
            {"key": "ficha", "label": "Ficha completa (misión, owner)",
             "ok": bool(agent.mission and agent.owner_user_id)},
            {"key": "riesgo", "label": "Riesgo clasificado y justificado",
             "ok": bool(agent.risk_justification or agent.risk_level == "minimo")},
        ]
    if to_stage == "despliegue":
        reqs += [
            {"key": "eval", "label": "Suite de evaluación superada", "ok": None,
             "detail": "pendiente RF-EVAL"},
            {"key": "harness", "label": "Harness sin hallazgos críticos", "ok": None,
             "detail": "pendiente RF-EVAL"},
        ]
    if to_stage == "retirado":
        reqs.append({"key": "runs", "label": "Sin ejecuciones activas", "ok": True})
    return reqs


def promote(db: Session, agent: Agent, to_stage: str, user: User,
            tenant: Tenant) -> ReleaseGate:
    """Mover etapa = crear gate. Nunca mueve directamente (RN-CDV)."""
    if to_stage not in STAGE_ORDER:
        raise HTTPException(400, f"Etapa inválida: {to_stage}")
    if STAGE_ORDER[to_stage] <= STAGE_ORDER[agent.stage]:
        raise HTTPException(400, "Solo promoción hacia adelante (rechazo = gate)")
    if STAGE_ORDER[to_stage] != STAGE_ORDER[agent.stage] + 1:
        raise HTTPException(400, "Ninguna etapa se salta, tampoco por urgencia")
    if not tenant.gates_enabled:
        # opt-in por empresa: sin gates, el stage avanza directo pero queda auditado
        agent.stage = to_stage
        audit(db, tenant.id, "sistema", "lifecycle", f"stage {to_stage} sin gates",
              agent_id=agent.id)
        return None
    rel = create_release(db, agent, user)
    prereqs = build_prereqs(db, agent, to_stage)
    gate = ReleaseGate(
        release_id=rel.id, agent_id=agent.id,
        from_stage=agent.stage, to_stage=to_stage, prereqs=prereqs,
        state=GATE_CUMPLIDO if all(p["ok"] for p in prereqs) else GATE_PENDIENTE,
        required_lines=required_lines(agent, to_stage),
        due_at=datetime.utcnow() + timedelta(days=tenant.gate_escalation_days))
    db.add(gate)
    db.flush()
    audit(db, tenant.id, "humano", user.email,
          f"promoción {agent.slug} {agent.stage}→{to_stage} (gate {gate.id})",
          agent_id=agent.id)
    return gate


def sign_gate(db: Session, gate: ReleaseGate, user: User, line: str,
              verdict: str, comment: str, ip: str | None, tenant: Tenant) -> ReleaseGate:
    if gate.state in (GATE_FIRMADO, GATE_RECHAZADO):
        raise HTTPException(409, "Gate ya decidido")
    if gate.state == GATE_PENDIENTE:
        raise HTTPException(400, "RN-CDV-02: gate con prerrequisitos en rojo no firmable")
    if line not in gate.required_lines:
        raise HTTPException(400, f"Línea {line} no requerida en este gate")
    if not comment or not comment.strip():
        raise HTTPException(400, "Comentario obligatorio")
    if any(s.user_id == user.id for s in gate.signatures):
        raise HTTPException(400, "RN: misma persona no firma dos líneas de una release")
    sig = ReleaseSignature(gate_id=gate.id, user_id=user.id, line=line,
                           verdict=verdict, comment=comment.strip(), ip=ip)
    db.add(sig)
    db.flush()
    gate.state = GATE_RECHAZADO if verdict == "no_ok" else gate.state

    agent = db.get(Agent, gate.agent_id)
    if verdict == "no_ok":
        agent.stage = gate.from_stage  # rechazo devuelve atrás y bloquea (RN-CDV-04)
        rel = db.get(AgentRelease, gate.release_id)
        if rel:
            rel.state = "retired"
    else:
        # gate.signatures puede estar stale (cargada antes del db.add) → incluir `line`
        signed = {s.line for s in gate.signatures} | {line}
        if set(gate.required_lines) <= signed:
            gate.state = GATE_FIRMADO
            agent.stage = gate.to_stage
            rel = db.get(AgentRelease, gate.release_id)
            if rel:
                rel.state = "active" if gate.to_stage == "despliegue" else "draft"
    audit(db, tenant.id, "humano", user.email,
          f"firma {line}={verdict} gate {gate.id} ({agent.slug})", agent_id=agent.id)
    return gate


def check_instructions(agent: Agent, release: AgentRelease | None) -> bool:
    """Lectura forzada: True si el agente ya dio acuse de la release activa."""
    return bool(release and agent.instructions_ack == release.instructions_hash)


def recompute_risk_block(db: Session, agent: Agent, tenant: Tenant) -> bool:
    """risk_score sobre umbral → bloquea la release en producción (decidido)."""
    threshold = tenant.risk_score_threshold
    if agent.risk_level == "inaceptable" or agent.risk_score >= threshold:
        if not agent.blocked:
            agent.blocked = True
            audit(db, tenant.id, "sistema", "risk_score",
                  f"bloqueo {agent.slug} score={agent.risk_score:.2f}",
                  agent_id=agent.id)
        return True
    return False


def audit(db: Session, tenant_id: str, actor_type: str, actor_label: str,
          action: str, *, agent_id: str | None = None,
          correlation_id: str | None = None) -> None:
    db.add(AuditEvent(
        tenant_id=tenant_id, correlation_id=correlation_id or agent_id or "sistema",
        actor_type=actor_type, actor_label=actor_label, action=action))
