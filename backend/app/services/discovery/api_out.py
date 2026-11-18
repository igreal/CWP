"""Representaciones para la API y las herramientas (sin datos personales: solo seudónimos)."""
from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.discovery import (
    DiscoveryActivity,
    DiscoveryActor,
    DiscoveryArtifact,
    DiscoveryCampaign,
    DiscoveryCase,
    DiscoveryEvent,
    DiscoverySource,
)
from app.services.discovery.common import human_duration


def _iso(d) -> Optional[str]:
    return d.isoformat() if d else None


def source_out(s: DiscoverySource) -> dict[str, Any]:
    from app.services.discovery.sources import SOURCE_LABELS

    return {"id": s.id, "tipo": s.kind, "tipo_nombre": SOURCE_LABELS.get(s.kind, s.kind), "nombre": s.name,
            "config": s.config or {}, "estado": s.status, "elementos": s.items_seen, "error": s.last_error,
            "sincronizada": _iso(s.last_sync_at)}


def campaign_out(db: Session, c: DiscoveryCampaign, *, full: bool = False) -> dict[str, Any]:
    from app.services.discovery.pipeline import is_running, legal_issues

    stats = c.stats or {}
    out = {
        "id": c.id, "nombre": c.name, "descripcion": c.description, "estado": c.status,
        "nivel_contenido": c.content_level, "en_ejecucion": is_running(c.id),
        "fuentes": [source_out(s) for s in c.sources],
        "contadores": {k: stats.get(k) for k in ("artefactos", "eventos", "actores", "casos", "excluidos",
                                                  "actividades")},
        "por_clase": stats.get("por_clase") or {}, "calidad": stats.get("calidad"),
        "tokens": c.tokens_used, "presupuesto_tokens": (c.scope or {}).get("presupuesto_tokens", 300000),
        "arrancada": _iso(c.started_at), "sincronizada": _iso(c.last_sync_at), "analizada": _iso(c.last_analysis_at),
        "pendiente_legal": legal_issues(c), "expediente_id": c.case_id,
    }
    if full:
        out.update({
            "alcance": c.scope or {}, "legal": c.legal or {}, "reglas_personalizadas": bool((c.rules_yaml or "").strip()),
            "modelo": {k: (c.classifier or {}).get(k) for k in ("n", "entrenado_en", "exactitud_entrenamiento")},
            "clasificacion": stats.get("clasificacion"),
            "procesos": [{"clave": k, "codigo": a.get("codigo"), "nombre": a.get("proceso") or a.get("grupo"),
                          "documentado": bool(a.get("proceso_id")), "casos": a.get("casos"),
                          "casos_mes": a.get("casos_mes"), "variantes": a.get("variantes"),
                          "fitness": a.get("fitness_media"), "lead_time_p50_s": a.get("lead_time_p50_s"),
                          "registro_oficial_p50_s": a.get("registro_oficial_p50_s")}
                         for k, a in (stats.get("analisis") or {}).items()],
        })
    return out


def artifact_out(a: DiscoveryArtifact) -> dict[str, Any]:
    return {"id": a.id, "tipo": a.kind, "titulo": a.title, "ruta": a.path, "mime": a.mime,
            "ubicacion": a.location_kind, "versiones": a.version_count, "editores": a.editor_count,
            "externo": a.external_audience, "claves": a.keys or [], "clase": a.clase, "clase_auto": a.clase_auto,
            "confianza": a.clase_confianza, "metodo": a.clase_metodo, "evidencias": a.clase_evidencias or [],
            "senales": a.features or {}, "ruido": (a.meta or {}).get("ruido"),
            "primera_vez": _iso(a.first_seen), "ultima_modificacion": _iso(a.last_modified)}


def case_timeline(db: Session, case: DiscoveryCase) -> dict[str, Any]:
    from app.models.org import OrgPosition, OrgProcess, OrgUnit

    acts = {a.id: a for a in db.query(DiscoveryActivity).filter(DiscoveryActivity.campaign_id == case.campaign_id)}
    positions = {p.id: p for p in db.query(OrgPosition).all()}
    units = {u.id: u for u in db.query(OrgUnit).all()}
    events = db.query(DiscoveryEvent).filter(DiscoveryEvent.case_id == case.id).order_by(DiscoveryEvent.ts).all()
    actor_ids = {e.actor_id for e in events if e.actor_id} | {r for e in events for r in (e.recipients or [])}
    actors = {a.id: a for a in db.query(DiscoveryActor).filter(DiscoveryActor.id.in_(actor_ids))} if actor_ids else {}
    arts = {a.id: a for a in db.query(DiscoveryArtifact).filter(
        DiscoveryArtifact.id.in_([e.artifact_id for e in events]))} if events else {}

    def who(aid: Optional[str]) -> Optional[dict[str, Any]]:
        a = actors.get(aid or "")
        if a is None:
            return None
        pos = positions.get(a.position_id or "")
        unit = units.get(a.unit_id or "")
        return {"seudonimo": a.pseudonym, "tipo": a.kind, "puesto": f"{pos.code} · {pos.title}" if pos else None,
                "unidad": unit.name if unit else None, "dominio": a.domain if a.kind == "externo" else None}

    proc = db.get(OrgProcess, case.process_id) if case.process_id else None
    return {
        "id": case.id, "clave": case.key, "proceso": {"id": proc.id, "codigo": proc.code, "nombre": proc.name} if proc else None,
        "grupo": case.cluster, "inicio": _iso(case.start_ts), "fin": _iso(case.end_ts),
        "duracion": human_duration(case.lead_time_s), "duracion_s": case.lead_time_s,
        "actividades": case.activities or [], "conformidad": case.conformance or {},
        "eventos": [{
            "id": e.id, "ts": _iso(e.ts), "accion": e.action,
            "actividad": acts[e.activity_id].name if e.activity_id in acts else e.action,
            "sistema": acts[e.activity_id].system if e.activity_id in acts else None,
            "paso": acts[e.activity_id].step_key if e.activity_id in acts else None,
            "oficial": acts[e.activity_id].in_official_system if e.activity_id in acts else None,
            "actor": who(e.actor_id), "destinatarios": [who(r) for r in (e.recipients or [])][:4],
            "externo": e.external, "anclado": bool((e.meta or {}).get("anclado")),
            "artefacto": {"id": e.artifact_id, "tipo": arts[e.artifact_id].kind, "titulo": arts[e.artifact_id].title,
                          "clase": arts[e.artifact_id].clase} if e.artifact_id in arts else None,
            "meta": {k: v for k, v in (e.meta or {}).items() if k in ("de", "a")},
        } for e in events],
    }
