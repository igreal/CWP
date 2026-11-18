"""Oportunidades: patrones de intervención a partir de los hallazgos, con su puntuación.

puntuación = frecuencia × esfuerzo × regularidad × datos ÷ riesgo   (cada factor de 1 a 5)

La intervención sugerida sigue la escalera de la metodología: primero abandonar o rediseñar,
después automatizar, y delegar en un digital worker solo cuando hace falta juicio.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.discovery import (
    OPP_DETECTED,
    DiscoveryActivity,
    DiscoveryCampaign,
    DiscoveryCase,
    DiscoveryEvent,
    DiscoveryFinding,
    DiscoveryOpportunity,
)
from app.services.discovery.common import band, human_duration

# patrón → (intervención sugerida, riesgo base, título, descripción)
PATTERNS: dict[str, tuple[str, int, str, str]] = {
    "triage_entrada": ("delegar", 2, "Triage de entrada: alta inmediata en {sistema}",
                       "Un digital worker recibe lo que llega por correo, extrae los datos, detecta duplicados y "
                       "abre el registro en {sistema} al momento. Elimina el tiempo en que el caso es invisible."),
    "validacion_asistida": ("delegar", 2, "Validación asistida de «{paso}»",
                            "El paso se resuelve hoy con consultas por correo. Un digital worker cruza los datos "
                            "con la información disponible y solo pregunta a una persona cuando no cuadran."),
    "aprobacion_en_sistema": ("redisenar", 4, "Llevar «{paso}» a {sistema}",
                              "La aprobación se da por correo y se registra después. Rediseñar para que se apruebe "
                              "en {sistema} (con la evidencia preparada) y el correo deje de ser la vía."),
    "registro_paralelo": ("abandonar", 2, "Retirar el registro paralelo «{actividad}»",
                          "Se mantiene a mano una herramienta que duplica lo que ya está (o debería estar) en el "
                          "sistema oficial. Retirarla y consultar el sistema oficial."),
    "paso_omitido": ("redisenar", 3, "Revisar el paso «{paso}»",
                     "El paso se salta en muchos casos: o sobra en el proceso oficial o falta un control."),
    "retrabajo": ("redisenar", 2, "Evitar el retrabajo: «{actividad}»",
                  "Validar en la entrada lo que hoy se devuelve después (datos obligatorios, formato)."),
    "cola": ("delegar", 3, "Descargar la cola antes de «{actividad}»",
             "Un digital worker prepara el trabajo que espera en la cola para que la persona solo decida."),
    "documentar": ("redisenar", 2, "Documentar el proceso «{grupo}»",
                   "Trabajo recurrente sin proceso en el mapa. Documentarlo (carriles y pasos) es el primer "
                   "paso para gobernarlo."),
    "traspasos": ("redisenar", 3, "Reducir traspasos entre unidades",
                  "Agrupar pasos consecutivos en la misma unidad o puesto."),
}


def _pattern_for(f: DiscoveryFinding, step_kinds: dict[tuple[str, str], str]) -> Optional[str]:
    if f.kind == "registro_tardio":
        return "triage_entrada"
    if f.kind == "sombra":
        kind = step_kinds.get((f.process_id or "", f.step_key or ""))
        return "aprobacion_en_sistema" if kind in ("aprobacion", "decision") else "validacion_asistida"
    if f.kind == "herramienta_sombra":
        return "registro_paralelo"
    if f.kind == "desvio":
        return "paso_omitido"
    if f.kind == "retrabajo":
        return "retrabajo"
    if f.kind == "cuello":
        return "cola"
    if f.kind == "no_documentado":
        return "documentar"
    if f.kind == "handoff":
        return "traspasos"
    return None


def _factors(db: Session, campaign: DiscoveryCampaign, f: DiscoveryFinding, pattern: str,
             analysis: dict[str, Any]) -> dict[str, Any]:
    per_month = float(analysis.get("casos_mes") or 0)
    freq = band(per_month, [10, 30, 60, 120])
    regular = band(float(analysis.get("variante_principal_pct") or 0), [0.2, 0.35, 0.5, 0.7])

    # Esfuerzo humano: eventos de personas por caso en las actividades del paso (o del grupo)
    q = (db.query(func.count(DiscoveryEvent.id))
         .join(DiscoveryActivity, DiscoveryActivity.id == DiscoveryEvent.activity_id)
         .filter(DiscoveryEvent.campaign_id == campaign.id))
    if f.process_id:
        q = q.filter(DiscoveryActivity.process_id == f.process_id)
    if f.step_key:
        q = q.filter(DiscoveryActivity.step_key == f.step_key)
    elif f.activity:
        q = q.filter(DiscoveryActivity.name == f.activity)
    touches = (q.scalar() or 0) / max(1, int(analysis.get("casos") or 1))
    wait_h = 0.0
    for key in ("espera_p50_s", "registro_p50_s"):
        if (f.metrics or {}).get(key):
            wait_h = max(wait_h, float(f.metrics[key]) / 3600)
    effort = max(band(touches, [1, 2, 3, 5]), band(wait_h, [4, 12, 24, 72]) - 1, 1)
    if pattern == "traspasos":
        touches = float((f.metrics or {}).get("traspasos_medios") or 0)
        effort = band(touches, [1, 2, 3, 5])

    # Datos estructurados: proporción de eventos en sistemas que no son correo
    sys_counts = Counter(dict(
        db.query(DiscoveryActivity.system, func.sum(DiscoveryActivity.n_events))
        .filter(DiscoveryActivity.campaign_id == campaign.id,
                DiscoveryActivity.process_id == f.process_id if f.process_id else DiscoveryActivity.process_id.is_(None))
        .group_by(DiscoveryActivity.system).all()))
    total = sum(int(v or 0) for v in sys_counts.values()) or 1
    structured = sum(int(v or 0) for k, v in sys_counts.items() if k != "correo") / total
    data = band(structured, [0.15, 0.3, 0.5, 0.7])

    risk = PATTERNS[pattern][1]
    if f.kind in ("sombra", "desvio") and any(w in (f.title or "").lower() for w in ("pago", "aprob")):
        risk = min(5, risk + 1)
    score = round(freq * effort * regular * data / max(1, risk), 1)
    return {
        "frecuencia": {"valor": freq, "explicacion": f"{per_month:g} casos al mes"},
        "esfuerzo": {"valor": effort, "explicacion": f"{touches:.1f} intervenciones humanas por caso"
                                                      + (f"; espera mediana {round(wait_h, 1)} h" if wait_h else "")},
        "regularidad": {"valor": regular, "explicacion":
                        f"variante principal en el {round(100 * float(analysis.get('variante_principal_pct') or 0))} % de los casos"},
        "datos": {"valor": data, "explicacion": f"{round(100 * structured)} % de la actividad en sistemas estructurados"},
        "riesgo": {"valor": risk, "explicacion": "según el tipo de intervención y si toca aprobaciones o pagos"},
        "puntuacion": score,
    }


def detect(db: Session, campaign: DiscoveryCampaign) -> dict[str, Any]:
    from app.models.org import OrgProcessStep

    analysis = (campaign.stats or {}).get("analisis") or {}
    step_kinds = {(s.process_id, s.key): s.kind for s in db.query(OrgProcessStep).all()}
    step_names = {(s.process_id, s.key): s.name for s in db.query(OrgProcessStep).all()}
    created = Counter()
    cache: dict[str, DiscoveryOpportunity] = {}
    for f in db.query(DiscoveryFinding).filter(DiscoveryFinding.campaign_id == campaign.id,
                                               DiscoveryFinding.status == "abierto"):
        if (f.metrics or {}).get("estructural"):
            continue
        pattern = _pattern_for(f, step_kinds)
        if pattern is None:
            continue
        a = analysis.get(f.process_id or "") or analysis.get(f"grupo:{f.cluster}") or {}
        intervention, _, title_t, desc_t = PATTERNS[pattern]
        sistema = " / ".join(s.capitalize() if s != "jira" else "Jira" for s in a.get("sistemas_oficiales") or []) \
            or "el sistema oficial"
        ctx = {"sistema": sistema, "paso": step_names.get((f.process_id, f.step_key), f.step_key or ""),
               "actividad": re.sub(r"^(Actualización|Alta|Generación) de ", "", f.activity or ""),
               "grupo": f.cluster or ""}
        fp = f"{campaign.id}|{pattern}|{f.process_id or f.cluster}|{f.step_key or f.activity or ''}"[:200]
        opp = cache.get(fp) or (db.query(DiscoveryOpportunity)
                                .filter(DiscoveryOpportunity.campaign_id == campaign.id,
                                        DiscoveryOpportunity.fingerprint == fp).first())
        if opp is None:
            opp = DiscoveryOpportunity(campaign_id=campaign.id, fingerprint=fp, status=OPP_DETECTED, pattern=pattern)
            db.add(opp)
            created["nuevas"] += 1
        cache[fp] = opp
        factors = _factors(db, campaign, f, pattern, a)
        opp.process_id = f.process_id
        opp.title = title_t.format(**ctx)[:300]
        opp.description = desc_t.format(**ctx) + f" Origen: {f.title}."
        opp.steps = [f.step_key] if f.step_key else []
        ids = set(opp.finding_ids or [])
        ids.add(f.id)
        opp.finding_ids = sorted(ids)
        opp.factors = factors
        opp.score = factors["puntuacion"]
        opp.suggested_intervention = intervention
        created["total"] += 1
    db.flush()
    return dict(created)


def opportunity_out(o: DiscoveryOpportunity) -> dict[str, Any]:
    return {
        "id": o.id, "titulo": o.title, "descripcion": o.description, "patron": o.pattern,
        "intervencion": o.suggested_intervention, "puntuacion": o.score, "factores": o.factors or {},
        "estado": o.status, "proceso_id": o.process_id, "pasos": o.steps or [], "hallazgos": o.finding_ids or [],
        "motivo_descarte": o.discard_reason, "campana_id": o.campaign_id,
        "creada": o.created_at.isoformat() if o.created_at else None,
    }


def evidence_cases(db: Session, opp: DiscoveryOpportunity, limit: int = 50) -> list[DiscoveryCase]:
    ids: list[str] = []
    for f in db.query(DiscoveryFinding).filter(DiscoveryFinding.id.in_(opp.finding_ids or [])):
        ids.extend(f.evidence_case_ids or [])
    cases = db.query(DiscoveryCase).filter(DiscoveryCase.id.in_(ids[:limit])).all() if ids else []
    if len(cases) < 5 and opp.process_id:
        cases = (db.query(DiscoveryCase).filter(DiscoveryCase.campaign_id == opp.campaign_id,
                                                DiscoveryCase.process_id == opp.process_id)
                 .order_by(DiscoveryCase.start_ts.desc()).limit(limit).all())
    return cases


__all__ = ["detect", "opportunity_out", "evidence_cases", "PATTERNS", "human_duration"]
