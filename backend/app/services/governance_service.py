"""CWP10 · servicios de gobernanza: config por empresa, risk_score vivo (G9),
suites de evaluación (G3/G13), dependencias (G12), insights (G7) y retención
de evidencia (G4).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.agent import Agent
from app.models.agent_run import (
    RUN_STATUS_ESCALATED, RUN_STATUS_FAILED, AgentRun, AgentRunStep,
)
from app.models.agent_bus import BusMessage
from app.models.governance import (
    AgentDependency, EvalCase, EvalDataset, EvalRun, InstructionAck,
    InsightSnapshot, TenantGovernance,
)
from app.models.lifecycle import (
    STAGE_DESPLIEGUE, AgentLifecycle, AgentRelease,
)
from app.models.llm_usage import LlmUsageEvent
from app.models.audit_event import AuditEvent
from app.services import lifecycle_service as lsvc

EVIDENCE_RETENTION_MAX_DAYS = 2555  # ~7 años


# ─────────────────────────── config por empresa ───────────────────────────

def get_governance(db: Session, tenant_id: str) -> TenantGovernance:
    gov = db.query(TenantGovernance).filter(TenantGovernance.tenant_id == tenant_id).first()
    if gov is None:
        gov = TenantGovernance(tenant_id=tenant_id)
        db.add(gov)
        db.flush()
    return gov


def governance_out(g: TenantGovernance) -> dict:
    return {
        "gates_enabled": g.gates_enabled,
        "eur_per_usd": g.eur_per_usd,
        "risk_threshold": g.risk_threshold,
        "evidence_retention_days": g.evidence_retention_days,
        "allow_user_agent_creation": g.allow_user_agent_creation,
        "otel_enabled": g.otel_enabled,
        "evidence_retention_max_days": EVIDENCE_RETENTION_MAX_DAYS,
    }


def update_governance(db: Session, tenant_id: str, data: dict) -> TenantGovernance:
    gov = get_governance(db, tenant_id)
    for k in ("gates_enabled", "eur_per_usd", "risk_threshold",
              "allow_user_agent_creation", "otel_enabled"):
        if k in data and data[k] is not None:
            setattr(gov, k, data[k])
    if data.get("evidence_retention_days") is not None:
        gov.evidence_retention_days = max(1, min(int(data["evidence_retention_days"]), EVIDENCE_RETENTION_MAX_DAYS))
    return gov


# ─────────────────────────── risk_score vivo (G9) ───────────────────────────

def compute_risk_score(db: Session, agent_id: str, window_days: int = 7) -> float:
    """Score 0–1 desde telemetría: fallos, escalados y errores de paso
    sobre el volumen de runs del agente en la ventana."""
    since = datetime.utcnow() - timedelta(days=window_days)
    total = db.query(func.count(AgentRun.id)).filter(
        AgentRun.agent_id == agent_id, AgentRun.created_at >= since).scalar() or 0
    if total == 0:
        return 0.0
    failed = db.query(func.count(AgentRun.id)).filter(
        AgentRun.agent_id == agent_id, AgentRun.created_at >= since,
        AgentRun.status == RUN_STATUS_FAILED).scalar() or 0
    escalated = db.query(func.count(AgentRun.id)).filter(
        AgentRun.agent_id == agent_id, AgentRun.created_at >= since,
        AgentRun.status == RUN_STATUS_ESCALATED).scalar() or 0
    err_steps = db.query(func.count(AgentRunStep.id)).join(
        AgentRun, AgentRun.id == AgentRunStep.run_id).filter(
        AgentRun.agent_id == agent_id, AgentRunStep.created_at >= since,
        AgentRunStep.kind == "error").scalar() or 0
    score = (failed / total) * 0.6 + (escalated / total) * 0.3 + min(1.0, err_steps / max(total, 1) / 4) * 0.1
    return round(min(1.0, score), 4)


def recompute_risk_scores(db: Session, threshold: float) -> list[str]:
    """Recalcula el score vivo de todos los agentes del tenant y aplica el
    bloqueo RN-CDV-07 cuando cruza el umbral. Devuelve agent_ids bloqueados."""
    blocked: list[str] = []
    gov_threshold = threshold
    for lc in db.query(AgentLifecycle).all():
        lc.risk_score = compute_risk_score(db, lc.agent_id)
        if lc.risk_score >= gov_threshold and not lc.blocked:
            lc.blocked = True
            agent = db.get(Agent, lc.agent_id)
            if agent:
                agent.enabled = False
            blocked.append(lc.agent_id)
    return blocked


def request_regate(db: Session, agent_id: str) -> bool:
    """Re-gate firmado para desbloquear una release congelada por risk_score."""
    lc = lsvc.get_lifecycle(db, agent_id)
    if not lc or not lc.blocked:
        return False
    gate = lsvc.open_gate(db, agent_id)
    if gate and gate.state == "firmado" and gate.to_stage == lc.stage:
        lc.blocked = False
        agent = db.get(Agent, agent_id)
        if agent and agent.status != "archivado":
            agent.enabled = True
        return True
    return False


# ─────────────────────────── evaluaciones (G3/G13) ───────────────────────────

def run_eval_dataset(db: Session, dataset: EvalDataset, release_id: Optional[str],
                     ran_by: str = "user") -> EvalRun:
    """Ejecuta los casos del dataset contra el agente. Juez configurable en
    policy.judge: 'substring' (por defecto) o 'llm' (FLAML/juez externo)."""
    cases = db.query(EvalCase).filter(EvalCase.dataset_id == dataset.id).all()
    results, passed = [], 0
    total_weight = sum(c.weight or 1.0 for c in cases) or 1.0
    score_num = 0.0
    for c in cases:
        ok, actual = _eval_case(db, dataset, c)
        results.append({"case_id": str(c.id), "ok": ok, "actual": actual[:500]})
        if ok:
            passed += 1
            score_num += (c.weight or 1.0)
    score = round(score_num / total_weight, 4)
    threshold = float((dataset.policy or {}).get("threshold", 0.8))
    run = EvalRun(
        dataset_id=str(dataset.id), release_id=release_id, score=score,
        passed=score >= threshold, total=len(cases), passed_cases=passed,
        results=results, ran_by=ran_by,
    )
    db.add(run)
    db.flush()
    return run


def _eval_case(db: Session, dataset: EvalDataset, case: EvalCase) -> tuple[bool, str]:
    """Evalúa un caso. Sin LLM judge disponible: coincidencia por contenido
    (todas las frases `expected` separadas por ';' deben aparecer en la salida)."""
    agent = db.get(Agent, dataset.agent_id) if dataset.agent_id else None
    actual = ""
    if agent is not None:
        actual = _invoke_agent_once(db, agent, case.input)
    expected_parts = [p.strip().lower() for p in (case.expected or "").split(";") if p.strip()]
    if not expected_parts:
        return False, actual
    low = actual.lower()
    ok = all(p in low for p in expected_parts)
    if (dataset.policy or {}).get("judge") == "llm" and not ok:
        ok = _llm_judge(db, dataset, case, actual)
    return ok, actual


def _invoke_agent_once(db: Session, agent: Agent, prompt: str) -> str:
    """Invocación mínima del agente para evaluación: usa el deployment
    configurado vía el servicio LLM de la plataforma, con su misión como
    sistema. Devuelve '' si el LLM no está disponible."""
    try:
        from app.services.llm.foundry_client import chat_completion
        resp = chat_completion(
            [
                {"role": "system", "content": agent.mission or "Eres un digital worker."},
                {"role": "user", "content": prompt},
            ],
            deployment=agent.llm_deployment,
        )
        content = getattr(resp, "choices", None)
        if content:
            return content[0].message.content or ""
        if isinstance(resp, dict):
            return resp.get("choices", [{}])[0].get("message", {}).get("content", "") or ""
    except Exception:  # noqa: BLE001 — evaluación nunca tumba el gate
        return ""
    return ""


def _llm_judge(db: Session, dataset: EvalDataset, case: EvalCase, actual: str) -> bool:
    """Juez LLM: ¿la salida cumple lo esperado? (segunda oportunidad de la
    política 'llm'). Sin LLM → conservador: no aprueba."""
    try:
        from app.services.llm.foundry_client import chat_completion
        resp = chat_completion(
            [{
                "role": "user",
                "content": (
                    "Evalúa si la SALIDA cumple lo ESPERADO. Responde solo OK o NO.\n\n"
                    f"ESPERADO:\n{case.expected}\n\nSALIDA:\n{actual}"
                ),
            }],
            deployment=(dataset.policy or {}).get("judge_deployment"),
        )
        content = getattr(resp, "choices", None)
        text = ""
        if content:
            text = content[0].message.content or ""
        elif isinstance(resp, dict):
            text = resp.get("choices", [{}])[0].get("message", {}).get("content", "") or ""
        return text.strip().upper().startswith("OK")
    except Exception:  # noqa: BLE001
        return False


def latest_eval_for_agent(db: Session, agent_id: str) -> Optional[EvalRun]:
    return (
        db.query(EvalRun)
        .join(EvalDataset, EvalDataset.id == EvalRun.dataset_id)
        .filter(EvalDataset.agent_id == agent_id, EvalDataset.enabled.is_(True))
        .order_by(EvalRun.created_at.desc())
        .first()
    )


# ─────────────────────────── instrucciones (G8) ───────────────────────────

def ensure_ack(db: Session, agent_id: str, subject_type: str, subject_id: str) -> bool:
    """Marca la lectura de instrucciones de la release activa. Devuelve True
    si el agente ya estaba al día (mismo hash)."""
    rel = lsvc.active_release(db, agent_id)
    if not rel:
        return True  # sin release activa no hay nada que leer
    ack = db.query(InstructionAck).filter(
        InstructionAck.release_id == str(rel.id),
        InstructionAck.subject_type == subject_type,
        InstructionAck.subject_id == subject_id,
    ).first()
    if ack is None:
        ack = InstructionAck(
            release_id=str(rel.id), agent_id=agent_id,
            subject_type=subject_type, subject_id=subject_id,
            acked_hash=rel.instructions_hash,
        )
        db.add(ack)
        db.flush()
        return False
    return ack.acked_hash == rel.instructions_hash


# ─────────────────────────── dependencias (G12) ───────────────────────────

def detect_dependencies(db: Session) -> int:
    """Deriva aristas del grafo desde la mensajería entre agentes (bus):
    sender_kind='agente' + sender_ref (slug) → recipient (slug)."""
    by_slug = {a.slug: a for a in db.query(Agent).all()}
    rows = db.query(
        BusMessage.sender_ref, BusMessage.recipient, func.count(BusMessage.id)
    ).filter(BusMessage.sender_kind == "agente",
             BusMessage.recipient.isnot(None), BusMessage.recipient != "",
             ).group_by(BusMessage.sender_ref, BusMessage.recipient).all()
    n = 0
    for frm_slug, to_slug, count in rows:
        frm, to = by_slug.get(frm_slug), by_slug.get(to_slug)
        if not frm or not to or str(frm.id) == str(to.id):
            continue
        exists = db.query(AgentDependency).filter(
            AgentDependency.agent_id == str(frm.id),
            AgentDependency.depends_on == str(to.id),
            AgentDependency.kind == "bus").first()
        if not exists:
            db.add(AgentDependency(
                agent_id=str(frm.id), depends_on=str(to.id), kind="bus",
                detail=f"{count} mensajes"))
            n += 1
        else:
            exists.detail = f"{count} mensajes"
            exists.detected_at = datetime.utcnow()
    return n


def dependency_graph(db: Session) -> dict:
    deps = db.query(AgentDependency).all()
    agents = {str(a.id): a for a in db.query(Agent).all()}
    nodes = [
        {"id": aid, "slug": a.slug, "name": a.name}
        for aid, a in agents.items()
        if any(str(d.agent_id) == aid or str(d.depends_on) == aid for d in deps)
    ]
    edges = [
        {"from": str(d.agent_id), "to": str(d.depends_on),
         "kind": d.kind, "detail": d.detail}
        for d in deps
    ]
    return {"nodes": nodes, "edges": edges}


# ─────────────────────────── insights (G7) ───────────────────────────

def materialize_insights(db: Session) -> int:
    """Job del worker: calcula y persiste las predicciones por agente.
    El MCP/API solo leen estas tablas (nunca entrenan en caliente)."""
    n = 0
    agents = db.query(Agent).all()
    since = datetime.utcnow() - timedelta(days=14)
    for a in agents:
        usage = db.query(
            func.sum(LlmUsageEvent.total_tokens),
            func.sum(LlmUsageEvent.cost_eur),
            func.count(LlmUsageEvent.id),
        ).filter(LlmUsageEvent.agent_id == str(a.id),
                 LlmUsageEvent.created_at >= since).first()
        tokens, eur, calls = (float(usage[0] or 0), float(usage[1] or 0), int(usage[2] or 0))
        # Tendencia simple: tokens/día medio de los últimos 14 días → previsión 30d
        daily = tokens / 14.0
        _upsert_insight(db, a, "quota_forecast", {
            "daily_tokens": round(daily, 1),
            "forecast_30d_tokens": round(daily * 30),
            "calls_14d": calls,
        })
        _upsert_insight(db, a, "cost_forecast", {
            "eur_14d": round(eur, 2),
            "forecast_30d_eur": round(eur / 14.0 * 30, 2),
        })
        lc = lsvc.get_lifecycle(db, str(a.id))
        if lc:
            _upsert_insight(db, a, "risk_trend", {
                "risk_score": lc.risk_score,
                "blocked": lc.blocked,
            })
        n += 1
    return n


def _upsert_insight(db: Session, agent: Agent, kind: str, payload: dict) -> None:
    snap = db.query(InsightSnapshot).filter(
        InsightSnapshot.agent_id == str(agent.id), InsightSnapshot.kind == kind).first()
    if snap is None:
        snap = InsightSnapshot(agent_id=str(agent.id), kind=kind)
        db.add(snap)
    snap.payload = payload
    snap.computed_at = datetime.utcnow()


def get_insights(db: Session, agent_id: str) -> dict:
    snaps = db.query(InsightSnapshot).filter(InsightSnapshot.agent_id == agent_id).all()
    return {s.kind: {"computed_at": s.computed_at.isoformat() if s.computed_at else None,
                     **(s.payload or {})} for s in snaps}


# ─────────────────────────── retención de evidencia (G4) ───────────────────────────

def purge_evidence(db: Session, retention_days: int) -> int:
    """Purgado conservador: conserva firmas/gates/releases (evidencia contractual);
    purga solo eventos de auditoría operativa más antiguos que la retención."""
    days = max(1, min(int(retention_days), EVIDENCE_RETENTION_MAX_DAYS))
    cutoff = datetime.utcnow() - timedelta(days=days)
    q = db.query(AuditEvent).filter(AuditEvent.created_at < cutoff)
    n = q.count()
    if n:
        q.delete(synchronize_session=False)
    return n
