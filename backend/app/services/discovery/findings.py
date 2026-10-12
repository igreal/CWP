"""Hallazgos a partir del análisis de cada proceso o grupo de casos.

Cada hallazgo lleva sus métricas y hasta 20 casos de evidencia. Se identifica por una huella
(tipo + proceso + paso/actividad) para que un nuevo análisis lo actualice en lugar de duplicarlo
y para que un hallazgo descartado no vuelva a aparecer.
"""
from __future__ import annotations

from collections import Counter
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.discovery import DiscoveryActivity, DiscoveryCampaign, DiscoveryCase, DiscoveryFinding
from app.services.discovery.common import human_duration, percentile

DAY = 86400
MAX_EVIDENCE = 20


def _pct(x: float) -> str:
    return f"{round(100 * x)} %"


def _sys_label(systems: list[str]) -> str:
    names = {"jira": "Jira", "sharepoint": "SharePoint", "correo": "el correo", "ficheros": "las carpetas"}
    return " / ".join(names.get(s, s) for s in systems) or "el sistema oficial"


def _upsert(db: Session, campaign: DiscoveryCampaign, seen: set[str], *, kind: str, fingerprint: str, title: str,
            description: str, metrics: dict[str, Any], evidence: list[str], severity: str,
            process_id: Optional[str] = None, cluster: Optional[str] = None, step_key: Optional[str] = None,
            activity: Optional[str] = None) -> DiscoveryFinding:
    fp = f"{campaign.id}|{fingerprint}"[:200]
    seen.add(fp)
    f = (db.query(DiscoveryFinding)
         .filter(DiscoveryFinding.campaign_id == campaign.id, DiscoveryFinding.fingerprint == fp).first())
    if f is None:
        f = DiscoveryFinding(campaign_id=campaign.id, fingerprint=fp, kind=kind, created_by="motor", title=title[:300])
        db.add(f)
        db.flush()
    f.title, f.description, f.metrics = title[:300], description, metrics
    f.evidence_case_ids = evidence[:MAX_EVIDENCE]
    f.severity = severity
    f.process_id, f.cluster, f.step_key, f.activity = process_id, cluster, step_key, activity
    return f


def detect(db: Session, campaign: DiscoveryCampaign) -> dict[str, Any]:
    analysis = (campaign.stats or {}).get("analisis") or {}
    seen: set[str] = set()
    counts: Counter = Counter()
    for gkey, a in analysis.items():
        cases = db.query(DiscoveryCase).filter(DiscoveryCase.campaign_id == campaign.id)
        if a.get("proceso_id"):
            cases = cases.filter(DiscoveryCase.process_id == a["proceso_id"]).all()
            for kind in _process_findings(db, campaign, seen, a, cases):
                counts[kind] += 1
        else:
            cases = cases.filter(DiscoveryCase.process_id.is_(None), DiscoveryCase.cluster == a.get("grupo")).all()
            if len(cases) >= int((campaign.scope or {}).get("min_casos_no_documentado", 8)):
                _upsert(db, campaign, seen, kind="no_documentado", fingerprint=f"no_documentado|{a.get('grupo')}",
                        cluster=a.get("grupo"),
                        title=f"Proceso no documentado: «{a.get('grupo')}» ({len(cases)} casos, {a.get('casos_mes')} al mes)",
                        description=("Hay trabajo recurrente que no corresponde a ningún proceso del mapa. "
                                     f"Variante principal en el {_pct(a.get('variante_principal_pct') or 0)} de los casos; "
                                     f"duración mediana {human_duration(a.get('lead_time_p50_s'))}."),
                        metrics={k: a.get(k) for k in ("casos", "casos_mes", "variantes", "variante_principal_pct",
                                                       "lead_time_p50_s", "lead_time_p90_s", "traspasos_medios")},
                        evidence=[c.id for c in cases], severity="media")
                counts["no_documentado"] += 1
    # Lo que ya no se detecta y nadie ha tocado se cierra solo
    for f in db.query(DiscoveryFinding).filter(DiscoveryFinding.campaign_id == campaign.id,
                                               DiscoveryFinding.created_by == "motor",
                                               DiscoveryFinding.status == "abierto"):
        if f.fingerprint not in seen and f.kind != "regresion":
            f.status = "resuelto"
    db.flush()
    return dict(counts)


def _process_findings(db: Session, campaign: DiscoveryCampaign, seen: set[str], a: dict[str, Any],
                      cases: list[DiscoveryCase]):
    pid = a["proceso_id"]
    systems = a.get("sistemas_oficiales") or []
    steps = a.get("pasos") or []
    n = len(cases)
    if n < 5:
        return

    # 1. Registro tardío en el sistema oficial
    lag = a.get("registro_oficial_p50_s")
    if lag is not None and lag >= DAY:
        lagged = sorted((c for c in cases if (c.conformance or {}).get("primer_evento_oficial_s") is not None),
                        key=lambda c: -(c.conformance or {})["primer_evento_oficial_s"])
        first = steps[0]["key"] if steps else None
        _upsert(db, campaign, seen, kind="registro_tardio", fingerprint=f"registro_tardio|{pid}", process_id=pid,
                step_key=first,
                title=f"{_sys_label(systems)} conoce el caso tarde: mediana {human_duration(lag)} desde que llega",
                description=("Entre la llegada del caso y su primer rastro en el sistema oficial pasa una mediana de "
                             f"{human_duration(lag)} (p90 {human_duration(a.get('registro_oficial_p90_s'))}). "
                             "Durante ese tiempo el trabajo es invisible para el seguimiento."),
                metrics={"registro_p50_s": lag, "registro_p90_s": a.get("registro_oficial_p90_s"),
                         "sin_sistema_pct": a.get("sin_sistema_oficial_pct"), "casos": n},
                evidence=[c.id for c in lagged], severity="alta" if lag >= 3 * DAY else "media")
        yield "registro_tardio"

    for s in steps:
        # 2. Paso hecho fuera del sistema oficial
        if s["fuera_de_sistema_pct"] >= 0.3 and s["observado_pct"] >= 0.2:
            ev = [c.id for c in cases if s["key"] in ((c.conformance or {}).get("fuera_de_sistema") or [])]
            acts = [x.name for x in db.query(DiscoveryActivity).filter(
                DiscoveryActivity.campaign_id == campaign.id, DiscoveryActivity.process_id == pid,
                DiscoveryActivity.step_key == s["key"], DiscoveryActivity.in_official_system.is_(False))]
            _upsert(db, campaign, seen, kind="sombra", fingerprint=f"sombra|{pid}|{s['key']}", process_id=pid,
                    step_key=s["key"],
                    title=f"«{s['nombre']}» se hace fuera de {_sys_label(systems)} en el {_pct(s['fuera_de_sistema_pct'])} de los casos",
                    description=("El paso oficial se resuelve por otra vía y el sistema solo lo registra después. "
                                 f"Actividades observadas: {', '.join(acts[:4]) or '—'}."),
                    metrics={**s, "actividades": acts}, evidence=ev,
                    severity="alta" if s["fuera_de_sistema_pct"] >= 0.6 else "media")
            yield "sombra"
        # 3. Paso omitido
        if s["omitido_pct"] >= 0.15 and s["tipo"] != "espera":
            ev = [c.id for c in cases if s["key"] in ((c.conformance or {}).get("omitidos") or [])]
            _upsert(db, campaign, seen, kind="desvio", fingerprint=f"desvio|{pid}|{s['key']}", process_id=pid,
                    step_key=s["key"],
                    title=f"«{s['nombre']}» no consta en el {_pct(s['omitido_pct'])} de los casos",
                    description="El proceso oficial exige este paso, pero en los casos reales no aparece o se salta.",
                    metrics=s, evidence=ev, severity="alta" if s["omitido_pct"] >= 0.5 else "media")
            yield "desvio"

    # 4. Retrabajo: actividades que se repiten dentro del caso
    loops = [c for c in cases if _has_loop(c.activities or [])]
    loop_pct = len(loops) / n
    if loop_pct >= 0.05:
        repeated = Counter(x for c in loops for x in _repeated(c.activities or []))
        top = repeated.most_common(1)[0][0] if repeated else None
        _upsert(db, campaign, seen, kind="retrabajo", fingerprint=f"retrabajo|{pid}", process_id=pid, activity=top,
                title=f"Retrabajo en el {_pct(loop_pct)} de los casos" + (f": se repite «{top}»" if top else ""),
                description="Hay casos que vuelven atrás (devoluciones, rectificaciones, segundas consultas).",
                metrics={"retrabajo_pct": round(loop_pct, 3), "repeticiones": dict(repeated.most_common(5)),
                         "casos": n},
                evidence=[c.id for c in loops], severity="alta" if loop_pct >= 0.2 else "media")
        yield "retrabajo"

    # 5. Cuellos de botella entre actividades
    trans = [t for t in a.get("transiciones") or [] if t["n"] >= max(5, 0.1 * n)]
    if trans:
        med = percentile([t["espera_p50_s"] for t in trans], 0.5) or 0
        hot = sorted((t for t in trans if t["espera_p50_s"] >= max(DAY, 2 * med)), key=lambda t: -t["espera_p50_s"])[:3]
        for t in hot:
            ev = [c.id for c in cases if _has_pair(c.activities or [], t["de"], t["a"])]
            step = _step_of(db, campaign, pid, t["a"])
            if t.get("calendario"):
                # Espera estructural: la actividad de destino ocurre en un hueco fijo (remesa, comité…)
                _upsert(db, campaign, seen, kind="cuello", fingerprint=f"calendario|{pid}|{t['a']}", process_id=pid,
                        step_key=step, activity=t["a"],
                        title=f"«{t['a']}» espera al calendario fijo ({t['calendario']}): mediana {human_duration(t['espera_p50_s'])}",
                        description=(f"El {round(100 * t['calendario_pct'])} % de las veces ocurre el {t['calendario']}. "
                                     "Es una espera estructural (remesa, comité): no se resuelve con agentes, "
                                     "sino cambiando la frecuencia del calendario si compensa."),
                        metrics={**t, "estructural": True}, evidence=ev, severity="baja")
                yield "cuello"
                continue
            _upsert(db, campaign, seen, kind="cuello", fingerprint=f"cuello|{pid}|{t['de']}|{t['a']}",
                    process_id=pid, step_key=step, activity=t["a"],
                    title=f"Espera de {human_duration(t['espera_p50_s'])} entre «{t['de']}» y «{t['a']}»",
                    description=(f"Ocurre en {t['n']} transiciones; p90 {human_duration(t['espera_p90_s'])}. "
                                 f"La mediana del resto de transiciones es {human_duration(med)}."),
                    metrics=t, evidence=ev, severity="alta" if t["espera_p50_s"] >= 3 * DAY else "media")
            yield "cuello"

    # 6. Colas visibles por puesto (respetando la agregación mínima)
    for q in a.get("colas") or []:
        if q.get("visible") and q["espera_p50_s"] >= DAY and q["n"] >= 10:
            from app.models.org import OrgPosition, OrgUnit

            label = None
            pos = db.get(OrgPosition, q["puesto_id"]) if q["puesto_id"] else None
            label = f"{pos.code} · {pos.title}" if pos else None
            if label is None:
                unit = db.get(OrgUnit, q["puesto_id"])
                label = unit.name if unit else "un puesto"
            _upsert(db, campaign, seen, kind="cuello", fingerprint=f"cola|{pid}|{q['puesto_id']}", process_id=pid,
                    title=f"Cola en {label}: mediana {human_duration(q['espera_p50_s'])} hasta actuar",
                    description=f"Medido sobre {q['n']} peticiones a {q['actores']} personas del puesto.",
                    metrics=q, evidence=[], severity="media")
            yield "cuello"

    # 7. Traspasos
    if (a.get("traspasos_medios") or 0) >= 3:
        _upsert(db, campaign, seen, kind="handoff", fingerprint=f"handoff|{pid}", process_id=pid,
                title=f"{a['traspasos_medios']} traspasos entre unidades por caso",
                description="Cada traspaso añade espera y riesgo de pérdida de contexto.",
                metrics={"traspasos_medios": a["traspasos_medios"]}, evidence=[], severity="media")
        yield "handoff"

    # 8. Herramientas paralelas
    for h in a.get("herramientas_paralelas") or []:
        if h["pct"] >= 0.4:
            _upsert(db, campaign, seen, kind="herramienta_sombra", fingerprint=f"herramienta|{pid}|{h['actividad']}",
                    process_id=pid, activity=h["actividad"],
                    title=f"«{h['actividad']}» acompaña al {_pct(h['pct'])} de los casos",
                    description=("Registro paralelo al sistema oficial: se mantiene a mano y duplica información. "
                                 "La relación con cada caso se infiere por tiempo y persona (±60 min)."),
                    metrics=h, evidence=[], severity="media")
            yield "herramienta_sombra"


def _has_loop(seq: list[str]) -> bool:
    return bool(_repeated(seq))


def _repeated(seq: list[str]) -> list[str]:
    seen, rep = set(), []
    for x in seq:
        if x in seen and x not in rep and not x.startswith("Actualización de"):
            rep.append(x)
        seen.add(x)
    return rep


def _has_pair(seq: list[str], a: str, b: str) -> bool:
    return any(seq[i] == a and seq[i + 1] == b for i in range(len(seq) - 1))


def _step_of(db: Session, campaign: DiscoveryCampaign, pid: str, activity: str) -> Optional[str]:
    row = (db.query(DiscoveryActivity.step_key)
           .filter(DiscoveryActivity.campaign_id == campaign.id, DiscoveryActivity.process_id == pid,
                   DiscoveryActivity.name == activity).first())
    return row[0] if row else None


def finding_out(f: DiscoveryFinding) -> dict[str, Any]:
    return {
        "id": f.id, "tipo": f.kind, "titulo": f.title, "descripcion": f.description, "severidad": f.severity,
        "estado": f.status, "proceso_id": f.process_id, "grupo": f.cluster, "paso": f.step_key,
        "actividad": f.activity, "metricas": f.metrics or {}, "casos": len(f.evidence_case_ids or []),
        "evidencias": list(f.evidence_case_ids or []), "creado_por": f.created_by,
        "creado": f.created_at.isoformat() if f.created_at else None,
    }
