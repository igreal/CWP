"""Evaluación de propuestas: replay histórico, métricas de sombra e impacto antes/después.

- **Replay**: el borrador del agente recibe casos históricos reales (seudonimizados, solo
  metadatos) y responde qué haría. No ejecuta herramientas. Se compara su decisión con lo que
  hicieron las personas en ese caso (tramitar / devolver al externo / escalar).
- **Sombra**: aceptación de los resultados del agente en expedientes con revisión humana.
- **Impacto**: métricas de los pasos afectados en los casos anteriores y posteriores al
  despliegue, con el mismo motor de minería.
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.logger import get_logger
from app.models.agent import Agent
from app.models.discovery import (
    DiscoveryActivity,
    DiscoveryActor,
    DiscoveryCampaign,
    DiscoveryCase,
    DiscoveryEvent,
    DiscoveryFinding,
    DiscoveryOpportunity,
    TransformationEvaluation,
    TransformationProposal,
)
from app.services.discovery.common import human_duration, percentile

logger = get_logger(__name__)

DECISIONS = ("tramitar", "devolver", "escalar")


def case_narrative(db: Session, case: DiscoveryCase, max_events: int = 25) -> str:
    acts = {a.id: a for a in db.query(DiscoveryActivity).filter(DiscoveryActivity.campaign_id == case.campaign_id)}
    actors = {a.id: a for a in db.query(DiscoveryActor).all()}
    lines = [f"Caso {case.key} · inicio {case.start_ts:%Y-%m-%d %H:%M}"]
    for e in (db.query(DiscoveryEvent).filter(DiscoveryEvent.case_id == case.id).order_by(DiscoveryEvent.ts)
              .limit(max_events)):
        a = acts.get(e.activity_id)
        who = actors.get(e.actor_id)
        rel = human_duration((e.ts - case.start_ts).total_seconds()) if e.ts > case.start_ts else "inicio"
        lines.append(f"- +{rel} · {a.name if a else e.action} · {a.system if a else ''} · "
                     f"{who.pseudonym + (' (externo)' if who.kind == 'externo' else '') if who else '—'}")
    return "\n".join(lines)


def human_outcome(case: DiscoveryCase) -> str:
    seq = case.activities or []
    if any(s.startswith("Correo a externo") for s in seq):
        return "devolver"
    if any(s.startswith("Aprobación por correo") for s in seq):
        return "escalar"
    return "tramitar"


REPLAY_SYSTEM = (
    "Eres {name}. Misión: {mission}\nReglas:\n{rules}\n\n"
    "Vas a ver un caso HISTÓRICO ya resuelto, descrito solo con metadatos (actividades, sistemas, tiempos y "
    "seudónimos). No ejecutes herramientas: di qué habrías hecho tú al recibir el caso.\n"
    "Responde SOLO con JSON: {{\"decision\": \"tramitar\" | \"devolver\" | \"escalar\", "
    "\"siguiente_paso\": \"...\", \"motivo\": \"...\"}}"
)


def _parse(text: str) -> Optional[dict[str, Any]]:
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    return d if isinstance(d, dict) and d.get("decision") in DECISIONS else None


def replay(db: Session, prop: TransformationProposal, n: Optional[int] = None,
           *, created_by: str = "humano") -> TransformationEvaluation:
    from app.services.discovery.opportunities import evidence_cases
    from app.services.llm.foundry_client import chat_completion

    agent = db.get(Agent, prop.draft_agent_id) if prop.draft_agent_id else None
    if agent is None:
        raise ValueError("La propuesta no tiene un agente borrador que evaluar")
    n = int(n or (prop.payload or {}).get("casos_prueba") or 20)
    opp = db.get(DiscoveryOpportunity, prop.opportunity_id) if prop.opportunity_id else None
    cases = evidence_cases(db, opp, limit=n) if opp else []
    if not cases and prop.process_id:
        cases = (db.query(DiscoveryCase).filter(DiscoveryCase.process_id == prop.process_id)
                 .order_by(DiscoveryCase.start_ts.desc()).limit(n).all())
    rules = "\n".join(f"- {r}" for r in (agent.reglas or [])) or "- (sin reglas)"
    system = REPLAY_SYSTEM.format(name=agent.name, mission=agent.mission or "", rules=rules)
    results, valid, agree, latencies = [], 0, 0, []
    error = None
    for c in cases[:n]:
        t0 = time.monotonic()
        try:
            resp = chat_completion([{"role": "system", "content": system},
                                    {"role": "user", "content": case_narrative(db, c)}],
                                   temperature=0, max_tokens=600, deployment=agent.llm_deployment)
        except Exception as exc:  # noqa: BLE001
            error = str(exc)
            break
        latencies.append(time.monotonic() - t0)
        text = resp.choices[0].message.content if resp.choices else ""
        d = _parse(text)
        expected = human_outcome(c)
        ok = bool(d) and d["decision"] == expected
        valid += 1 if d else 0
        agree += 1 if ok else 0
        results.append({"caso": c.key, "esperado": expected, "agente": d["decision"] if d else None,
                        "coincide": ok, "motivo": (d or {}).get("motivo", "")[:300]})
    total = len(results)
    if error and not total:
        verdict, note = "insuficiente", f"No se pudo consultar el modelo: {error[:300]}"
    elif total < 5:
        verdict, note = "insuficiente", f"Solo {total} casos evaluables (mínimo 5)"
    else:
        rate_valid, rate_agree = valid / total, agree / total
        verdict = "apto" if rate_valid >= 0.8 and rate_agree >= 0.7 else "no_apto"
        note = (f"{agree} de {total} decisiones coinciden con lo que hicieron las personas; "
                f"{valid} respuestas válidas.")
    ev = TransformationEvaluation(
        proposal_id=prop.id, kind="replay", cases=total,
        acceptance=round(agree / total, 3) if total else None,
        metrics={"respuestas_validas": valid, "coincidencias": agree, "resultados": results,
                 "latencia_media_s": round(sum(latencies) / len(latencies), 1) if latencies else None,
                 "nota_metodo": "Replay sin herramientas sobre metadatos; mide criterio, no ejecución."},
        verdict=verdict, note=note, created_by=created_by)
    db.add(ev)
    db.flush()
    return ev


def shadow(db: Session, prop: TransformationProposal) -> TransformationEvaluation:
    from app.services.case_service import review_metrics

    agent = db.get(Agent, prop.draft_agent_id) if prop.draft_agent_id else None
    row = next((r for r in review_metrics(db) if agent and r.get("slug") == agent.slug), None) or {}
    ev = TransformationEvaluation(
        proposal_id=prop.id, kind="sombra", cases=int(row.get("revisados") or 0), acceptance=row.get("aceptacion"),
        metrics=row, verdict=None, note="Resultados del agente revisados por personas en expedientes")
    db.add(ev)
    db.flush()
    return ev


# ─────────────────────────── impacto ───────────────────────────


def _window_metrics(cases: list[DiscoveryCase], steps: list[str]) -> dict[str, Any]:
    out: dict[str, Any] = {"casos": len(cases)}
    if not cases:
        return out
    out["lead_time_p50_h"] = round((percentile([c.lead_time_s or 0 for c in cases], 0.5) or 0) / 3600, 1)
    lags = [(c.conformance or {}).get("primer_evento_oficial_s") for c in cases]
    lags = [x for x in lags if x is not None]
    if lags:
        out["registro_oficial_p50_h"] = round((percentile(lags, 0.5) or 0) / 3600, 2)
    for k in steps:
        seen = [c for c in cases if k in ((c.conformance or {}).get("pasos_ts") or {})]
        if seen:
            out[f"{k}.fuera_de_sistema_pct"] = round(
                sum(1 for c in seen if k in (c.conformance or {}).get("fuera_de_sistema", [])) / len(seen), 3)
            out[f"{k}.omitido_pct"] = round(1 - len(seen) / len(cases), 3)
    return out


def impact(db: Session, prop: TransformationProposal) -> dict[str, Any]:
    if not prop.deployed_at or not prop.process_id:
        return {"disponible": False, "motivo": "La propuesta no se ha desplegado o no tiene proceso"}
    q = db.query(DiscoveryCase).filter(DiscoveryCase.process_id == prop.process_id)
    if prop.campaign_id:
        q = q.filter(DiscoveryCase.campaign_id == prop.campaign_id)
    cases = q.all()
    steps = list((prop.payload or {}).get("pasos") or [])
    before = [c for c in cases if c.start_ts and c.start_ts < prop.deployed_at]
    after = [c for c in cases if c.start_ts and c.start_ts >= prop.deployed_at]
    b, a = _window_metrics(before, steps), _window_metrics(after, steps)
    delta = {}
    for k, v in a.items():
        if k != "casos" and isinstance(v, (int, float)) and isinstance(b.get(k), (int, float)) and b[k]:
            delta[k] = round((v - b[k]) / b[k], 3)
    return {"disponible": len(after) >= 5, "antes": b, "despues": a, "variacion": delta,
            "desplegada": prop.deployed_at.isoformat(), "calculado": datetime.utcnow().isoformat(timespec="seconds")}


def check_regressions(db: Session, campaign: DiscoveryCampaign) -> int:
    """Tras cada análisis: si un KPI de una propuesta desplegada empeora > 20 %, hallazgo «regresion»."""
    n = 0
    props = (db.query(TransformationProposal)
             .filter(TransformationProposal.campaign_id == campaign.id,
                     TransformationProposal.deployed_at.isnot(None),
                     TransformationProposal.status.in_(["sombra", "hitl", "hotl", "implantada", "medida"])).all())
    for prop in props:
        res = impact(db, prop)
        if not res.get("disponible"):
            continue
        prop.kpis_medidos = res
        worse = {k: v for k, v in (res.get("variacion") or {}).items() if v > 0.2}
        if not worse:
            continue
        fp = f"{campaign.id}|regresion|{prop.id}"
        f = db.query(DiscoveryFinding).filter(DiscoveryFinding.fingerprint == fp).first()
        if f is None:
            f = DiscoveryFinding(campaign_id=campaign.id, fingerprint=fp, kind="regresion", created_by="motor",
                                 process_id=prop.process_id, title=f"Regresión tras {prop.code}: {', '.join(worse)}",
                                 severity="alta")
            db.add(f)
            n += 1
        f.description = "Tras desplegar la propuesta, estos indicadores empeoran más de un 20 %."
        f.metrics = {"propuesta": prop.code, "variacion": worse}
        f.status = "abierto"
    db.flush()
    return n
