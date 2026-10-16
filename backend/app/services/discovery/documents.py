"""Documentación del proceso real (Memory Crystal) y procesos descubiertos en el mapa CWM."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.discovery import (
    DiscoveryActivity,
    DiscoveryActor,
    DiscoveryCampaign,
    DiscoveryCase,
    DiscoveryEvent,
    DiscoveryFinding,
    DiscoveryVariant,
)
from app.services.discovery.common import human_duration, norm


def _pct(x: Optional[float]) -> str:
    return "—" if x is None else f"{round(100 * x)} %"


def process_markdown(db: Session, campaign: DiscoveryCampaign, group_key: str) -> tuple[str, str]:
    """(ruta, markdown) del proceso real de un proceso oficial o grupo de casos."""
    from app.models.org import OrgProcess

    a = ((campaign.stats or {}).get("analisis") or {}).get(group_key)
    if not a:
        raise ValueError("No hay análisis para ese proceso en la campaña")
    proc = db.get(OrgProcess, a["proceso_id"]) if a.get("proceso_id") else None
    title = proc.name if proc else f"{a.get('grupo')} (no documentado)"
    slug = (proc.code if proc else "grupo-" + norm(a.get("grupo") or "x").replace(" ", "-")).lower()
    variants = (db.query(DiscoveryVariant)
                .filter(DiscoveryVariant.campaign_id == campaign.id,
                        DiscoveryVariant.process_id == a.get("proceso_id") if proc
                        else DiscoveryVariant.cluster == a.get("grupo"))
                .order_by(DiscoveryVariant.frequency.desc()).limit(5).all())
    findings = (db.query(DiscoveryFinding)
                .filter(DiscoveryFinding.campaign_id == campaign.id, DiscoveryFinding.status == "abierto",
                        DiscoveryFinding.process_id == a.get("proceso_id") if proc
                        else DiscoveryFinding.cluster == a.get("grupo")).all())
    lines = [
        f"# Proceso real · {title}",
        "",
        f"> Generado por Kiril Spider (campaña «{campaign.name}») el {datetime.utcnow():%Y-%m-%d}. "
        "Solo metadatos y seudónimos; las métricas son por puesto o unidad.",
        "",
        "## Resumen",
        "",
        f"- Casos analizados: **{a['casos']}** ({a.get('casos_mes')} al mes), del {a['desde'][:10]} al {a['hasta'][:10]}.",
        f"- Duración mediana: **{human_duration(a.get('lead_time_p50_s'))}** (p90 {human_duration(a.get('lead_time_p90_s'))}).",
        f"- Variantes: {a.get('variantes')}; la principal cubre el {_pct(a.get('variante_principal_pct'))} de los casos.",
    ]
    if proc:
        lines += [
            f"- Ajuste al proceso oficial (fitness medio): **{a.get('fitness_media')}**.",
            f"- Primer rastro en el sistema oficial ({', '.join(a.get('sistemas_oficiales') or []) or '—'}): "
            f"mediana {human_duration(a.get('registro_oficial_p50_s'))}.",
            f"- Casos con retrabajo: {_pct(a.get('retrabajo_casos_pct'))}. Traspasos medios entre unidades: {a.get('traspasos_medios')}.",
            "",
            "## Pasos oficiales frente a lo observado",
            "",
            "| Paso | Observado | Fuera del sistema | Omitido | Espera mediana | Duración mediana |",
            "|---|---|---|---|---|---|",
        ]
        for s in a.get("pasos") or []:
            lines.append(f"| {s['nombre']} | {_pct(s['observado_pct'])} | {_pct(s['fuera_de_sistema_pct'])} | "
                         f"{_pct(s['omitido_pct'])} | {human_duration(s['espera_p50_s'])} | "
                         f"{human_duration(s['duracion_p50_s'])} |")
        if a.get("actividades_sin_paso"):
            lines += ["", "Actividades reales sin paso oficial: " + ", ".join(f"«{x}»" for x in a["actividades_sin_paso"][:12]) + "."]
    lines += ["", "## Variantes principales", ""]
    for i, v in enumerate(variants, 1):
        lines.append(f"{i}. **{v.frequency} casos** · mediana {human_duration(v.lead_time_p50)}: "
                     + " → ".join(v.activities[:14]) + (" → …" if len(v.activities) > 14 else ""))
    lines += ["", "## Esperas más largas entre actividades", "", "| De | A | Veces | Espera mediana | p90 |", "|---|---|---|---|---|"]
    for t in sorted(a.get("transiciones") or [], key=lambda t: -t["espera_p50_s"])[:8]:
        lines.append(f"| {t['de']} | {t['a']} | {t['n']} | {human_duration(t['espera_p50_s'])} | {human_duration(t['espera_p90_s'])} |")
    lines += ["", "## Hallazgos abiertos", ""]
    for f in sorted(findings, key=lambda f: {"alta": 0, "media": 1, "baja": 2}.get(f.severity, 3)):
        lines.append(f"- **[{f.severity}] {f.title}** — {f.description or ''} ({len(f.evidence_case_ids or [])} casos de evidencia)")
    if not findings:
        lines.append("- Ninguno.")
    return f"procesos/{slug}-real.md", "\n".join(lines) + "\n"


def write_process_doc(db: Session, campaign: DiscoveryCampaign, group_key: str) -> str:
    from app.services.discovery.unit import ensure_areas
    from app.services.knowledge_storage import get_knowledge_storage

    ensure_areas(db)
    path, md = process_markdown(db, campaign, group_key)
    get_knowledge_storage().save(path, md.encode("utf-8"))
    return path


def propose_process(db: Session, campaign: DiscoveryCampaign, cluster: str) -> Any:
    """Crea un proceso «descubierto» en el mapa a partir de la variante principal de un grupo."""
    from app.models.org import OrgPosition, OrgProcess, OrgProcessStep

    v = (db.query(DiscoveryVariant)
         .filter(DiscoveryVariant.campaign_id == campaign.id, DiscoveryVariant.cluster == cluster)
         .order_by(DiscoveryVariant.frequency.desc()).first())
    if v is None:
        raise ValueError(f"No hay casos del grupo «{cluster}»")
    n = db.query(func.count(OrgProcess.id)).filter(OrgProcess.code.like("DESC-%")).scalar() or 0
    code = f"DESC-{n + 1:03d}"
    acts = {a.name: a for a in db.query(DiscoveryActivity).filter(DiscoveryActivity.campaign_id == campaign.id,
                                                                   DiscoveryActivity.process_id.is_(None))}
    act_names = {x.id: k for k, x in acts.items()}
    # Puesto dominante de cada actividad (por los actores de sus eventos)
    actors = {a.id: a for a in db.query(DiscoveryActor).all()}
    pos_by_act: dict[str, Counter] = defaultdict(Counter)
    ext_by_act: Counter = Counter()
    case_ids = [c.id for c in db.query(DiscoveryCase.id).filter(DiscoveryCase.campaign_id == campaign.id,
                                                                DiscoveryCase.cluster == cluster)]
    for act_id, actor_id in (db.query(DiscoveryEvent.activity_id, DiscoveryEvent.actor_id)
                             .filter(DiscoveryEvent.case_id.in_(case_ids))):
        a = actors.get(actor_id)
        if a is None:
            continue
        name = act_names.get(act_id)
        if name is None:
            continue
        if a.kind == "externo":
            ext_by_act[name] += 1
        elif a.position_id:
            pos_by_act[name][a.position_id] += 1
    lanes: list[dict[str, Any]] = []
    lane_of_pos: dict[str, str] = {}
    for name in v.activities:
        if pos_by_act[name]:
            pid = pos_by_act[name].most_common(1)[0][0]
            if pid not in lane_of_pos:
                pos = db.get(OrgPosition, pid)
                key = f"p{len(lane_of_pos) + 1}"
                lane_of_pos[pid] = key
                lanes.append({"key": key, "name": pos.title if pos else "Puesto", "kind": "humano", "position_id": pid})
    if any(ext_by_act[n] for n in v.activities):
        lanes.insert(0, {"key": "externo", "name": "Externo", "kind": "externo"})
    systems = sorted({acts[n].system for n in v.activities if n in acts and acts[n].system != "correo"})
    for s in systems:
        lanes.append({"key": s, "name": s.capitalize() if s != "sharepoint" else "SharePoint", "kind": "sistema"})
    proc = OrgProcess(code=code, name=f"{cluster.capitalize()} (descubierto)", status="descubierto",
                      description=(f"Proceso descubierto por Kiril Spider en la campaña «{campaign.name}» a partir de "
                                   f"{v.frequency} casos de la variante principal. Revísalo antes de activarlo."),
                      frequency=None, lanes=lanes, discovered_campaign_id=campaign.id)
    db.add(proc)
    db.flush()
    db.add(OrgProcessStep(process_id=proc.id, position=0, key="inicio", name="Inicio", kind="inicio",
                          lane_key=lanes[0]["key"] if lanes else None))
    for i, name in enumerate(v.activities[:30], 1):
        lane = None
        if ext_by_act[name] and not pos_by_act[name]:
            lane = "externo"
        elif pos_by_act[name]:
            lane = lane_of_pos.get(pos_by_act[name].most_common(1)[0][0])
        kind = "aprobacion" if name.lower().startswith("aprob") else "tarea"
        db.add(OrgProcessStep(process_id=proc.id, position=i, key=f"p{i}", name=name[:200], kind=kind,
                              lane_key=lane, current_level=0, target_level=0))
    db.add(OrgProcessStep(process_id=proc.id, position=len(v.activities[:30]) + 1, key="fin", name="Fin", kind="fin",
                          lane_key=lanes[0]["key"] if lanes else None))
    db.flush()
    return proc
