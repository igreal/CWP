"""API de CWP Spider: Descubrimiento (``/api/descubrimiento``) y Transformación (``/api/transformacion``).

Lectura: permiso de página. Escritura: EDIT_PAGE_* + CSRF. Cada cambio queda en auditoría.
Permisos especiales (no los tiene ningún rol de sistema): DISCOVERY_CONTENT (ver muestras de
contenido) y DISCOVERY_REIDENTIFY (deshacer un seudónimo; cada uso se audita).
"""
from __future__ import annotations

import contextvars
import threading
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import (
    _is_platform_superadmin,
    _user_permission_names,
    require_page_edit,
    require_page_view,
)
from app.models.discovery import (
    CAMPAIGN_DRAFT,
    CLASSES,
    CONTENT_LEVELS,
    FINDING_KINDS,
    INTERVENTIONS,
    SOURCE_KINDS,
    DiscoveryActivity,
    DiscoveryActor,
    DiscoveryActorKey,
    DiscoveryArtifact,
    DiscoveryCampaign,
    DiscoveryCase,
    DiscoveryFinding,
    DiscoveryOpportunity,
    DiscoverySource,
    DiscoveryVariant,
    TransformationProposal,
)
from app.models.user import User

router = APIRouter()
transform_router = APIRouter()

_view = require_page_view("descubrimiento")
_edit = require_page_edit("descubrimiento")
_tview = require_page_view("transformacion")
_tedit = require_page_edit("transformacion")

PERM_CONTENT = "DISCOVERY_CONTENT"
PERM_REIDENTIFY = "DISCOVERY_REIDENTIFY"


def _audit(db: Session, user: User, action: str, detail: str) -> None:
    from app.services.inbox_service import record_audit

    record_audit(db, correlation_id="spider", actor_type="user", actor_label=user.email, action=action,
                 detail=detail[:1000], user_id=user.id)


def _has(db: Session, user: User, perm: str) -> bool:
    return _is_platform_superadmin(db, user) or perm in _user_permission_names(db, user)


def _campaign(db: Session, cid: str) -> DiscoveryCampaign:
    c = db.get(DiscoveryCampaign, cid)
    if c is None:
        raise HTTPException(404, "Campaña no encontrada")
    return c


def _bad(exc: Exception) -> HTTPException:
    return HTTPException(400, str(exc))


def _background(fn, *args) -> None:
    """Ejecuta fn(db, *args) en un hilo con el contexto de empresa y su propia sesión."""
    from app.core.database import SessionLocal

    def job():
        db = SessionLocal()
        try:
            fn(db, *args)
            db.commit()
        except Exception:  # noqa: BLE001
            db.rollback()
        finally:
            db.close()

    ctx = contextvars.copy_context()
    threading.Thread(target=ctx.run, args=(job,), daemon=True, name="cwp-spider-api").start()


# ─────────────────────────── esquemas ───────────────────────────


class CampaignIn(BaseModel):
    name: str = Field(min_length=3, max_length=200)
    description: Optional[str] = None
    content_level: Literal["metadatos", "muestra", "contenido"] = "metadatos"
    scope: dict[str, Any] = Field(default_factory=dict)
    legal: dict[str, Any] = Field(default_factory=dict)


class CampaignPatch(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    content_level: Optional[Literal["metadatos", "muestra", "contenido"]] = None
    scope: Optional[dict[str, Any]] = None
    legal: Optional[dict[str, Any]] = None


class SourceIn(BaseModel):
    kind: str
    name: str = Field(min_length=2, max_length=200)
    config: dict[str, Any] = Field(default_factory=dict)


class SourcePatch(BaseModel):
    name: Optional[str] = None
    config: Optional[dict[str, Any]] = None
    status: Optional[Literal["activa", "pausada"]] = None
    reset_cursor: bool = False


class StartIn(BaseModel):
    continua: bool = False


class RunIn(BaseModel):
    sincronizar: bool = True
    usar_llm: bool = True


class LabelIn(BaseModel):
    artefacto: str
    clase: str


class RulesIn(BaseModel):
    yaml: str


class ActivityPatch(BaseModel):
    nombre: Optional[str] = None
    paso: Optional[str] = None


class FindingPatch(BaseModel):
    estado: Literal["abierto", "descartado"]


class GroupIn(BaseModel):
    grupo: str


class DocIn(BaseModel):
    clave: str


class CredentialsIn(BaseModel):
    data: dict[str, Any]


class DemoIn(BaseModel):
    casos: int = Field(default=160, ge=20, le=2000)
    dias: int = Field(default=120, ge=30, le=730)
    mejora_desde_dias: int = Field(default=20, ge=0, le=90)
    etiquetas: int = Field(default=40, ge=0, le=300)
    con_propuestas: bool = True


# ─────────────────────────── metadatos y resumen ───────────────────────────


@router.get("/meta")
def meta(_: User = Depends(_view)):
    from app.services.discovery.sources import SOURCE_LABELS

    return {"clases": list(CLASSES), "fuentes": [{"tipo": k, "nombre": SOURCE_LABELS.get(k, k)} for k in SOURCE_KINDS],
            "niveles_contenido": list(CONTENT_LEVELS), "tipos_hallazgo": list(FINDING_KINDS),
            "intervenciones": list(INTERVENTIONS)}


@router.get("/resumen")
def resumen(db: Session = Depends(get_db), user: User = Depends(_view)):
    from app.services.discovery.api_out import campaign_out

    camps = db.query(DiscoveryCampaign).order_by(DiscoveryCampaign.created_at.desc()).all()
    return {
        "campanas": [campaign_out(db, c) for c in camps],
        "hallazgos_abiertos": db.query(func.count(DiscoveryFinding.id)).filter(DiscoveryFinding.status == "abierto").scalar(),
        "oportunidades": db.query(func.count(DiscoveryOpportunity.id)).filter(
            DiscoveryOpportunity.status.in_(["detectada", "propuesta"])).scalar(),
        "propuestas_pendientes": db.query(func.count(TransformationProposal.id)).filter(
            TransformationProposal.status == "propuesta").scalar(),
        "permisos": {"contenido": _has(db, user, PERM_CONTENT), "reidentificar": _has(db, user, PERM_REIDENTIFY)},
    }


# ─────────────────────────── campañas ───────────────────────────


@router.get("/campanas")
def list_campaigns(db: Session = Depends(get_db), _: User = Depends(_view)):
    from app.services.discovery.api_out import campaign_out

    return [campaign_out(db, c) for c in db.query(DiscoveryCampaign).order_by(DiscoveryCampaign.created_at.desc())]


@router.post("/campanas", status_code=201)
def create_campaign(payload: CampaignIn, db: Session = Depends(get_db), user: User = Depends(_edit)):
    c = DiscoveryCampaign(name=payload.name.strip(), description=payload.description, status=CAMPAIGN_DRAFT,
                          content_level=payload.content_level, scope=payload.scope, legal=payload.legal,
                          owner_user_id=user.id)
    db.add(c)
    db.flush()
    _audit(db, user, "SPIDER_CAMPAIGN_CREATE", c.name)
    db.commit()
    return {"id": c.id}


@router.get("/campanas/{cid}")
def get_campaign(cid: str, db: Session = Depends(get_db), _: User = Depends(_view)):
    from app.services.discovery.api_out import campaign_out

    return campaign_out(db, _campaign(db, cid), full=True)


@router.patch("/campanas/{cid}")
def patch_campaign(cid: str, payload: CampaignPatch, db: Session = Depends(get_db), user: User = Depends(_edit)):
    c = _campaign(db, cid)
    data = payload.model_dump(exclude_unset=True)
    if "content_level" in data and c.status != CAMPAIGN_DRAFT and data["content_level"] != c.content_level:
        raise HTTPException(400, "El nivel de contenido solo se cambia con la campaña en borrador")
    if "legal" in data and c.status != CAMPAIGN_DRAFT:
        raise HTTPException(400, "La base legal solo se cambia con la campaña en borrador")
    for k, v in data.items():
        setattr(c, {"name": "name", "description": "description", "content_level": "content_level",
                    "scope": "scope", "legal": "legal"}[k], v)
    _audit(db, user, "SPIDER_CAMPAIGN_UPDATE", f"{c.name}: {', '.join(data)}")
    db.commit()
    return {"id": c.id}


@router.delete("/campanas/{cid}", status_code=204)
def delete_campaign(cid: str, db: Session = Depends(get_db), user: User = Depends(_edit)):
    from app.services.discovery.pipeline import delete_campaign as delete

    c = _campaign(db, cid)
    name = c.name
    delete(db, c)
    _audit(db, user, "SPIDER_CAMPAIGN_DELETE", name)
    db.commit()
    return Response(status_code=204)


@router.post("/campanas/{cid}/fuentes", status_code=201)
def add_source(cid: str, payload: SourceIn, db: Session = Depends(get_db), user: User = Depends(_edit)):
    c = _campaign(db, cid)
    if payload.kind not in SOURCE_KINDS:
        raise HTTPException(400, f"Tipo de fuente desconocido: {payload.kind}")
    s = DiscoverySource(campaign_id=c.id, kind=payload.kind, name=payload.name.strip(), config=payload.config)
    db.add(s)
    db.flush()
    _audit(db, user, "SPIDER_SOURCE_ADD", f"{c.name}: {s.kind} {s.name}")
    db.commit()
    return {"id": s.id}


@router.patch("/fuentes/{sid}")
def patch_source(sid: str, payload: SourcePatch, db: Session = Depends(get_db), user: User = Depends(_edit)):
    s = db.get(DiscoverySource, sid)
    if s is None:
        raise HTTPException(404, "Fuente no encontrada")
    _campaign(db, s.campaign_id)
    _campaign(db, s.campaign_id)  # IDOR: la campaña decide el departamento
    if payload.name is not None:
        s.name = payload.name
    if payload.config is not None:
        s.config = payload.config
    if payload.status is not None:
        s.status = payload.status
    if payload.reset_cursor:
        s.cursor = {}
    _audit(db, user, "SPIDER_SOURCE_UPDATE", s.name)
    db.commit()
    return {"id": s.id}


@router.delete("/fuentes/{sid}", status_code=204)
def delete_source(sid: str, db: Session = Depends(get_db), user: User = Depends(_edit)):
    s = db.get(DiscoverySource, sid)
    if s is None:
        raise HTTPException(404, "Fuente no encontrada")
    _campaign(db, s.campaign_id)
    _campaign(db, s.campaign_id)
    _audit(db, user, "SPIDER_SOURCE_DELETE", s.name)
    db.delete(s)
    db.commit()
    return Response(status_code=204)


@router.post("/fuentes/{sid}/probar")
def test_source(sid: str, db: Session = Depends(get_db), _: User = Depends(_edit)):
    from app.services.discovery.sources import SourceError, source_class

    s = db.get(DiscoverySource, sid)
    if s is None:
        raise HTTPException(404, "Fuente no encontrada")
    _campaign(db, s.campaign_id)
    try:
        return source_class(s.kind)(db, s, s.campaign).check()
    except SourceError as exc:
        return {"ok": False, "error": str(exc)}


@router.post("/campanas/{cid}/arrancar")
def start_campaign(cid: str, payload: StartIn, db: Session = Depends(get_db), user: User = Depends(_edit)):
    from app.services.discovery.pipeline import CampaignError, start, submit

    c = _campaign(db, cid)
    try:
        start(db, c, continuous=payload.continua)
    except CampaignError as exc:
        raise _bad(exc) from exc
    _audit(db, user, "SPIDER_CAMPAIGN_START", f"{c.name} (EIPD {c.legal.get('eipd_ref')})")
    db.commit()
    submit(c)
    return {"estado": c.status}


@router.post("/campanas/{cid}/pausar")
def pause_campaign(cid: str, db: Session = Depends(get_db), user: User = Depends(_edit)):
    from app.services.discovery.pipeline import CampaignError, pause

    c = _campaign(db, cid)
    try:
        pause(db, c)
    except CampaignError as exc:
        raise _bad(exc) from exc
    _audit(db, user, "SPIDER_CAMPAIGN_PAUSE", c.name)
    db.commit()
    return {"estado": c.status}


@router.post("/campanas/{cid}/cerrar")
def close_campaign(cid: str, db: Session = Depends(get_db), user: User = Depends(_edit)):
    from app.services.discovery.pipeline import close

    c = _campaign(db, cid)
    close(db, c)
    _audit(db, user, "SPIDER_CAMPAIGN_CLOSE", c.name)
    db.commit()
    return {"estado": c.status}


@router.post("/campanas/{cid}/ejecutar", status_code=202)
def run_campaign(cid: str, payload: RunIn, db: Session = Depends(get_db), user: User = Depends(_edit)):
    from app.services.discovery.pipeline import is_running, legal_issues

    c = _campaign(db, cid)
    if payload.sincronizar and legal_issues(c):
        raise HTTPException(400, "Completa la base legal y las fuentes antes de leer datos")
    if payload.sincronizar and c.status not in ("en_curso", "continua"):
        raise HTTPException(400, "Arranca la campaña antes de sincronizar sus fuentes")
    if is_running(c.id):
        return {"en_ejecucion": True}
    _audit(db, user, "SPIDER_CAMPAIGN_RUN", c.name)
    db.commit()

    def job(db2: Session, campaign_id: str, sync: bool, llm: bool):
        from app.services.discovery.pipeline import _inflight, _lock, run

        try:
            run(db2, db2.get(DiscoveryCampaign, campaign_id), sync=sync, use_llm=llm)
        finally:
            with _lock:
                _inflight.discard(campaign_id)

    from app.services.discovery.pipeline import _inflight, _lock

    with _lock:
        _inflight.add(c.id)
    _background(job, c.id, payload.sincronizar, payload.usar_llm)
    return {"en_ejecucion": True}


# ─────────────────────────── clasificación y etiquetado ───────────────────────────


@router.get("/campanas/{cid}/etiquetado")
def labeling(cid: str, limit: int = Query(30, ge=1, le=100), db: Session = Depends(get_db), _: User = Depends(_view)):
    from app.services.discovery.api_out import artifact_out
    from app.services.discovery.classify import labeling_queue, quality

    c = _campaign(db, cid)
    return {"cola": [artifact_out(a) for a in labeling_queue(db, c, limit)], "calidad": quality(db, c)}


@router.post("/campanas/{cid}/etiquetas")
def add_label(cid: str, payload: LabelIn, db: Session = Depends(get_db), user: User = Depends(_edit)):
    from app.services.discovery.classify import label

    c = _campaign(db, cid)
    a = db.get(DiscoveryArtifact, payload.artefacto)
    if a is None or a.campaign_id != c.id:
        raise HTTPException(404, "Artefacto no encontrado")
    if payload.clase not in CLASSES:
        raise HTTPException(400, "Clase desconocida")
    label(db, c, a, payload.clase, user.id)
    db.commit()
    return {"ok": True}


@router.post("/campanas/{cid}/reentrenar")
def retrain(cid: str, db: Session = Depends(get_db), user: User = Depends(_edit)):
    from app.services.discovery.classify import classify_campaign, quality, retrain as do

    c = _campaign(db, cid)
    res = do(db, c)
    if res.get("entrenado"):
        classify_campaign(db, c, use_llm=False)
    _audit(db, user, "SPIDER_CLASSIFIER_RETRAIN", f"{c.name}: {res}")
    db.commit()
    return {**res, "calidad": quality(db, c)}


@router.get("/campanas/{cid}/calidad")
def get_quality(cid: str, db: Session = Depends(get_db), _: User = Depends(_view)):
    from app.services.discovery.classify import quality

    return quality(db, _campaign(db, cid))


@router.get("/campanas/{cid}/reglas")
def get_rules(cid: str, db: Session = Depends(get_db), _: User = Depends(_view)):
    from app.services.discovery.classify import DEFAULT_RULES_YAML

    c = _campaign(db, cid)
    return {"yaml": c.rules_yaml or DEFAULT_RULES_YAML, "personalizadas": bool((c.rules_yaml or "").strip())}


@router.put("/campanas/{cid}/reglas")
def put_rules(cid: str, payload: RulesIn, db: Session = Depends(get_db), user: User = Depends(_edit)):
    from app.services.discovery.classify import validate_rules_yaml

    c = _campaign(db, cid)
    try:
        rules = validate_rules_yaml(payload.yaml)
    except ValueError as exc:
        raise _bad(exc) from exc
    c.rules_yaml = payload.yaml
    _audit(db, user, "SPIDER_RULES_UPDATE", f"{c.name}: {len(rules)} reglas")
    db.commit()
    return {"reglas": len(rules)}


@router.get("/campanas/{cid}/artefactos")
def list_artifacts(cid: str, clase: Optional[str] = None, q: Optional[str] = None,
                   limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0),
                   db: Session = Depends(get_db), _: User = Depends(_view)):
    from app.services.discovery.api_out import artifact_out

    query = db.query(DiscoveryArtifact).filter(DiscoveryArtifact.campaign_id == cid)
    if clase:
        query = query.filter(DiscoveryArtifact.clase == clase) if clase != "sin_clasificar" else \
            query.filter(DiscoveryArtifact.clase.is_(None))
    if q:
        query = query.filter(DiscoveryArtifact.title.ilike(f"%{q}%"))
    total = query.count()
    rows = query.order_by(DiscoveryArtifact.first_seen.desc().nullslast()).offset(offset).limit(limit).all()
    return {"total": total, "artefactos": [artifact_out(a) for a in rows]}


@router.get("/artefactos/{aid}/muestra")
def artifact_sample(aid: str, db: Session = Depends(get_db), user: User = Depends(_view)):
    from pathlib import Path

    if not _has(db, user, PERM_CONTENT):
        raise HTTPException(403, "Ver contenido requiere el permiso DISCOVERY_CONTENT")
    a = db.get(DiscoveryArtifact, aid)
    if a is None:
        raise HTTPException(404, "Artefacto no encontrado")
    if not a.content_ref or not Path(a.content_ref).exists():
        return {"muestra": None, "motivo": "La campaña trabaja solo con metadatos o no hay muestra"}
    _audit(db, user, "SPIDER_CONTENT_VIEW", f"artefacto {a.id}")
    db.commit()
    return {"muestra": Path(a.content_ref).read_text(encoding="utf-8")}


@router.post("/actores/{actor_id}/reidentificar")
def reidentify(actor_id: str, motivo: str = Query(..., min_length=10), db: Session = Depends(get_db),
               user: User = Depends(_view)):
    from app.core.crypto import decrypt_str

    if not _has(db, user, PERM_REIDENTIFY):
        raise HTTPException(403, "Reidentificar requiere el permiso DISCOVERY_REIDENTIFY")
    actor = db.get(DiscoveryActor, actor_id)
    key = db.get(DiscoveryActorKey, actor_id)
    if actor is None or key is None:
        raise HTTPException(404, "Actor no encontrado")
    _audit(db, user, "SPIDER_REIDENTIFY", f"{actor.pseudonym}: {motivo}")
    db.commit()
    return {"seudonimo": actor.pseudonym, "correo": decrypt_str(key.email_enc), "nombre": decrypt_str(key.display_enc)}


# ─────────────────────────── procesos reales ───────────────────────────


def _group_filter(q, model, key: str):
    return q.filter(model.cluster == key[6:]) if key.startswith("grupo:") else q.filter(model.process_id == key)


@router.get("/campanas/{cid}/procesos/{clave:path}/casos")
def process_cases(cid: str, clave: str, limit: int = Query(50, ge=1, le=500), variante: Optional[str] = None,
                  db: Session = Depends(get_db), _: User = Depends(_view)):
    q = _group_filter(db.query(DiscoveryCase).filter(DiscoveryCase.campaign_id == cid), DiscoveryCase, clave)
    if variante:
        q = q.filter(DiscoveryCase.variant_id == variante)
    rows = q.order_by(DiscoveryCase.start_ts.desc()).limit(limit).all()
    return [{"id": c.id, "clave": c.key, "inicio": c.start_ts.isoformat() if c.start_ts else None,
             "duracion_s": c.lead_time_s, "eventos": c.n_events, "actividades": c.activities,
             "fitness": (c.conformance or {}).get("fitness"), "omitidos": (c.conformance or {}).get("omitidos"),
             "fuera_de_sistema": (c.conformance or {}).get("fuera_de_sistema")} for c in rows]


@router.get("/campanas/{cid}/procesos/{clave:path}")
def process_detail(cid: str, clave: str, db: Session = Depends(get_db), _: User = Depends(_view)):
    from app.models.org import OrgProcess

    c = _campaign(db, cid)
    a = ((c.stats or {}).get("analisis") or {}).get(clave)
    if a is None:
        raise HTTPException(404, "Sin análisis para ese proceso")
    variants = _group_filter(db.query(DiscoveryVariant).filter(DiscoveryVariant.campaign_id == c.id),
                             DiscoveryVariant, clave).order_by(DiscoveryVariant.frequency.desc()).limit(15).all()
    proc = db.get(OrgProcess, clave) if not clave.startswith("grupo:") else None
    official = None
    if proc is not None:
        official = {"id": proc.id, "codigo": proc.code, "nombre": proc.name, "carriles": proc.lanes,
                    "pasos": [{"key": s.key, "nombre": s.name, "tipo": s.kind, "carril": s.lane_key, "dara": s.dara,
                               "nivel_actual": s.current_level, "nivel_objetivo": s.target_level,
                               "medido": s.medido} for s in sorted(proc.steps, key=lambda s: s.position)]}
    return {"analisis": a, "oficial": official,
            "variantes": [{"id": v.id, "actividades": v.activities, "casos": v.frequency,
                           "lead_time_p50_s": v.lead_time_p50, "lead_time_p90_s": v.lead_time_p90} for v in variants]}


@router.get("/casos/{case_id}")
def case_detail(case_id: str, db: Session = Depends(get_db), _: User = Depends(_view)):
    from app.services.discovery.api_out import case_timeline

    c = db.get(DiscoveryCase, case_id)
    if c is None:
        raise HTTPException(404, "Caso no encontrado")
    return case_timeline(db, c)


@router.get("/campanas/{cid}/actividades")
def list_activities(cid: str, proceso: Optional[str] = None, db: Session = Depends(get_db), _: User = Depends(_view)):
    q = db.query(DiscoveryActivity).filter(DiscoveryActivity.campaign_id == cid)
    if proceso:
        q = q.filter(DiscoveryActivity.process_id.is_(None)) if proceso.startswith("grupo:") else \
            q.filter(DiscoveryActivity.process_id == proceso)
    return [{"id": a.id, "nombre": a.name, "sistema": a.system, "proceso_id": a.process_id, "paso": a.step_key,
             "oficial": a.in_official_system, "eventos": a.n_events, "nombrada_por": a.named_by}
            for a in q.order_by(DiscoveryActivity.n_events.desc())]


@router.patch("/actividades/{act_id}")
def patch_activity(act_id: str, payload: ActivityPatch, db: Session = Depends(get_db), user: User = Depends(_edit)):
    a = db.get(DiscoveryActivity, act_id)
    if a is None:
        raise HTTPException(404, "Actividad no encontrada")
    if payload.nombre:
        a.name = payload.nombre.strip()[:200]
    if payload.paso is not None:
        a.step_key = payload.paso or None
    a.named_by = "humano"
    _audit(db, user, "SPIDER_ACTIVITY_UPDATE", f"{a.name} → {a.step_key or '—'}")
    db.commit()
    return {"id": a.id, "nota": "Se aplica en el próximo análisis"}


@router.get("/campanas/{cid}/hallazgos")
def list_findings(cid: str, estado: Optional[str] = "abierto", db: Session = Depends(get_db),
                  _: User = Depends(_view)):
    from app.services.discovery.findings import finding_out

    q = db.query(DiscoveryFinding).filter(DiscoveryFinding.campaign_id == cid)
    if estado:
        q = q.filter(DiscoveryFinding.status == estado)
    order = {"alta": 0, "media": 1, "baja": 2}
    return sorted((finding_out(f) for f in q), key=lambda f: (order.get(f["severidad"], 3), f["titulo"]))


@router.patch("/hallazgos/{fid}")
def patch_finding(fid: str, payload: FindingPatch, db: Session = Depends(get_db), user: User = Depends(_edit)):
    f = db.get(DiscoveryFinding, fid)
    if f is None:
        raise HTTPException(404, "Hallazgo no encontrado")
    f.status = payload.estado
    _audit(db, user, "SPIDER_FINDING_UPDATE", f"{f.title}: {payload.estado}")
    db.commit()
    return {"id": f.id, "estado": f.status}


@router.post("/campanas/{cid}/procesos-descubiertos", status_code=201)
def create_discovered_process(cid: str, payload: GroupIn, db: Session = Depends(get_db), user: User = Depends(_edit)):
    from app.services.discovery.documents import propose_process

    try:
        proc = propose_process(db, _campaign(db, cid), payload.grupo.replace("grupo:", ""))
    except ValueError as exc:
        raise _bad(exc) from exc
    _audit(db, user, "SPIDER_PROCESS_DISCOVERED", proc.code)
    db.commit()
    return {"id": proc.id, "codigo": proc.code}


@router.post("/campanas/{cid}/documentar")
def document_process(cid: str, payload: DocIn, db: Session = Depends(get_db), user: User = Depends(_edit)):
    from app.services.discovery.documents import write_process_doc

    try:
        path = write_process_doc(db, _campaign(db, cid), payload.clave)
    except ValueError as exc:
        raise _bad(exc) from exc
    _audit(db, user, "SPIDER_PROCESS_DOC", path)
    db.commit()
    return {"ruta": path}


@router.get("/campanas/{cid}/xes")
def export_xes(cid: str, proceso: Optional[str] = None, db: Session = Depends(get_db), user: User = Depends(_view)):
    from app.services.discovery.mining import export_xes as xes

    c = _campaign(db, cid)
    body = xes(db, c, proceso)
    _audit(db, user, "SPIDER_XES_EXPORT", c.name)
    db.commit()
    return Response(content=body, media_type="application/xml",
                    headers={"Content-Disposition": f'attachment; filename="spider-{cid[:8]}.xes"'})


# ─────────────────────────── integraciones, unidad y demo ───────────────────────────


@router.get("/integraciones")
def integrations(db: Session = Depends(get_db), _: User = Depends(_view)):
    from app.services.discovery.sources.credentials import summary

    return summary(db)


@router.put("/integraciones/{provider}")
def put_integration(provider: str, payload: CredentialsIn, db: Session = Depends(get_db), user: User = Depends(_edit)):
    from app.services.discovery.sources.credentials import save_credentials

    try:
        save_credentials(db, provider, payload.data)
    except ValueError as exc:
        raise _bad(exc) from exc
    _audit(db, user, "SPIDER_INTEGRATION_SAVE", provider)
    db.commit()
    return {"ok": True}


@router.delete("/integraciones/{provider}", status_code=204)
def delete_integration(provider: str, db: Session = Depends(get_db), user: User = Depends(_edit)):
    from app.services.discovery.sources.credentials import delete_credentials

    delete_credentials(db, provider)
    _audit(db, user, "SPIDER_INTEGRATION_DELETE", provider)
    db.commit()
    return Response(status_code=204)


@router.get("/unidad")
def unit_status(db: Session = Depends(get_db), _: User = Depends(_view)):
    from app.services.discovery.unit import AGENTS, installed_agents

    have = installed_agents(db)
    return [{"rol": s["rol"], "nombre": s["name"], "mision": s["mission"],
             "agente": {"slug": have[s["rol"]].slug, "activo": have[s["rol"]].enabled} if s["rol"] in have else None}
            for s in AGENTS]


@router.post("/unidad")
def install_unit(db: Session = Depends(get_db), user: User = Depends(_edit)):
    from app.services.discovery.unit import install

    try:
        res = install(db, user.id)
    except ValueError as exc:
        raise _bad(exc) from exc
    _audit(db, user, "SPIDER_UNIT_INSTALL", ", ".join(res["creados"]) or "sin cambios")
    db.commit()
    return res


@router.post("/demo", status_code=201)
def demo(payload: DemoIn, db: Session = Depends(get_db), user: User = Depends(_edit)):
    """Campaña de demostración completa (datos ficticios): sincroniza, etiqueta, analiza y propone."""
    from app.services.discovery.demo_flow import run_demo

    res = run_demo(db, user, casos=payload.casos, dias=payload.dias, mejora_desde_dias=payload.mejora_desde_dias,
                   etiquetas=payload.etiquetas, con_propuestas=payload.con_propuestas)
    _audit(db, user, "SPIDER_DEMO", res["campana_id"])
    db.commit()
    return res


# ═════════════════════════════ Transformación ═════════════════════════════


class OppPatch(BaseModel):
    estado: Literal["descartada", "detectada"]
    motivo: Optional[str] = None


class ProposalIn(BaseModel):
    oportunidad: Optional[str] = None
    payload: Optional[dict[str, Any]] = None
    titulo: Optional[str] = None


class ProposalPut(BaseModel):
    payload: dict[str, Any]


class DecisionIn(BaseModel):
    nota: Optional[str] = None


class AdvanceIn(BaseModel):
    a: Optional[str] = None
    nota: Optional[str] = None
    forzar: bool = False


class DiscardIn(BaseModel):
    motivo: str = Field(min_length=3)


class ReplayIn(BaseModel):
    casos: int = Field(default=20, ge=5, le=200)
    segundo_plano: bool = True


def _proposal(db: Session, pid: str) -> TransformationProposal:
    p = db.get(TransformationProposal, pid)
    if p is None:
        p = db.query(TransformationProposal).filter(TransformationProposal.code == pid).first()
    if p is None:
        raise HTTPException(404, "Propuesta no encontrada")
    return p


@transform_router.get("/oportunidades")
def list_opps(campana: Optional[str] = None, estado: Optional[str] = None, db: Session = Depends(get_db),
              _: User = Depends(_tview)):
    from app.services.discovery.opportunities import opportunity_out

    q = db.query(DiscoveryOpportunity)
    if campana:
        q = q.filter(DiscoveryOpportunity.campaign_id == campana)
    if estado:
        q = q.filter(DiscoveryOpportunity.status == estado)
    return [opportunity_out(o) for o in q.order_by(DiscoveryOpportunity.score.desc())]


@transform_router.patch("/oportunidades/{oid}")
def patch_opp(oid: str, payload: OppPatch, db: Session = Depends(get_db), user: User = Depends(_tedit)):
    o = db.get(DiscoveryOpportunity, oid)
    if o is None:
        raise HTTPException(404, "Oportunidad no encontrada")
    if payload.estado == "descartada" and not (payload.motivo or "").strip():
        raise HTTPException(400, "Indica el motivo del descarte")
    o.status, o.discard_reason = payload.estado, payload.motivo
    _audit(db, user, "SPIDER_OPPORTUNITY_UPDATE", f"{o.title}: {payload.estado}")
    db.commit()
    return {"id": o.id, "estado": o.status}


@transform_router.get("/oportunidades/{oid}/borrador")
def opp_draft(oid: str, db: Session = Depends(get_db), _: User = Depends(_tview)):
    from app.services.discovery.proposals import draft_from_opportunity

    o = db.get(DiscoveryOpportunity, oid)
    if o is None:
        raise HTTPException(404, "Oportunidad no encontrada")
    return draft_from_opportunity(db, o)


@transform_router.get("/catalogo")
def catalog(q: str = Query(..., min_length=2), tipo: str = "todo", db: Session = Depends(get_db),
            _: User = Depends(_tview)):
    from app.services.discovery.proposals import catalog_search

    return catalog_search(db, q, tipo, limit=20)


@transform_router.get("/propuestas")
def list_proposals(estado: Optional[str] = None, db: Session = Depends(get_db), _: User = Depends(_tview)):
    from app.services.discovery.proposals import proposal_out

    q = db.query(TransformationProposal)
    if estado:
        q = q.filter(TransformationProposal.status == estado)
    return [proposal_out(db, p) for p in q.order_by(TransformationProposal.created_at.desc())]


@transform_router.post("/propuestas", status_code=201)
def create_proposal(payload: ProposalIn, db: Session = Depends(get_db), user: User = Depends(_tedit)):
    from app.services.discovery.proposals import ProposalError, create_proposal as create, draft_from_opportunity

    opp = db.get(DiscoveryOpportunity, payload.oportunidad) if payload.oportunidad else None
    if payload.oportunidad and opp is None:
        raise HTTPException(404, "Oportunidad no encontrada")
    data = payload.payload or (draft_from_opportunity(db, opp) if opp else None)
    if data is None:
        raise HTTPException(400, "Indica una oportunidad o el contrato completo")
    try:
        p = create(db, data, opportunity=opp, title=payload.titulo, created_by="humano")
    except ProposalError as exc:
        raise _bad(exc) from exc
    _audit(db, user, "SPIDER_PROPOSAL_CREATE", f"{p.code} {p.title}")
    db.commit()
    return {"id": p.id, "codigo": p.code, "bloqueo": p.blocked_reason}


@transform_router.get("/propuestas/{pid}")
def get_proposal(pid: str, db: Session = Depends(get_db), _: User = Depends(_tview)):
    from app.services.discovery.proposals import proposal_out

    return proposal_out(db, _proposal(db, pid), full=True)


@transform_router.put("/propuestas/{pid}")
def put_proposal(pid: str, payload: ProposalPut, db: Session = Depends(get_db), user: User = Depends(_tedit)):
    from app.services.discovery.proposals import ProposalError, update_payload

    p = _proposal(db, pid)
    try:
        update_payload(db, p, payload.payload)
    except ProposalError as exc:
        raise _bad(exc) from exc
    _audit(db, user, "SPIDER_PROPOSAL_EDIT", p.code)
    db.commit()
    return {"id": p.id, "bloqueo": p.blocked_reason}


@transform_router.get("/propuestas/{pid}/diff")
def proposal_diff(pid: str, db: Session = Depends(get_db), _: User = Depends(_tview)):
    from app.services.discovery.proposals import diff_against_target

    return diff_against_target(db, _proposal(db, pid))


@transform_router.post("/propuestas/{pid}/aprobar")
def approve_proposal(pid: str, payload: DecisionIn, db: Session = Depends(get_db), user: User = Depends(_tedit)):
    from app.services.discovery.proposals import ProposalError, approve

    p = _proposal(db, pid)
    try:
        approve(db, p, user, payload.nota)
    except (ProposalError, ValueError) as exc:
        db.rollback()
        raise _bad(exc) from exc
    _audit(db, user, "SPIDER_PROPOSAL_APPROVE", p.code)
    db.commit()
    return {"estado": p.status, "agente_borrador": p.draft_agent_id}


@transform_router.post("/propuestas/{pid}/avanzar")
def advance_proposal(pid: str, payload: AdvanceIn, db: Session = Depends(get_db), user: User = Depends(_tedit)):
    from app.services.discovery.proposals import ProposalError, advance

    p = _proposal(db, pid)
    before = p.status
    try:
        advance(db, p, user, to=payload.a, note=payload.nota, force=payload.forzar)
    except (ProposalError, ValueError) as exc:
        db.rollback()
        raise _bad(exc) from exc
    _audit(db, user, "SPIDER_PROPOSAL_ADVANCE", f"{p.code}: {before} → {p.status}" + (" (forzado)" if payload.forzar else ""))
    db.commit()
    return {"estado": p.status}


@transform_router.post("/propuestas/{pid}/descartar")
def discard_proposal(pid: str, payload: DiscardIn, db: Session = Depends(get_db), user: User = Depends(_tedit)):
    from app.services.discovery.proposals import ProposalError, discard

    p = _proposal(db, pid)
    try:
        discard(db, p, user, payload.motivo)
    except ProposalError as exc:
        raise _bad(exc) from exc
    _audit(db, user, "SPIDER_PROPOSAL_DISCARD", f"{p.code}: {payload.motivo}")
    db.commit()
    return {"estado": p.status}


@transform_router.post("/propuestas/{pid}/replay", status_code=202)
def replay_proposal(pid: str, payload: ReplayIn, db: Session = Depends(get_db), user: User = Depends(_tedit)):
    from app.services.discovery.evaluation import replay

    p = _proposal(db, pid)
    if not p.draft_agent_id:
        raise HTTPException(400, "La propuesta no tiene agente borrador: apruébala antes")
    _audit(db, user, "SPIDER_PROPOSAL_REPLAY", p.code)
    db.commit()
    if payload.segundo_plano:
        _background(lambda db2, prop_id, n: replay(db2, db2.get(TransformationProposal, prop_id), n), p.id, payload.casos)
        return {"en_ejecucion": True}
    ev = replay(db, p, payload.casos)
    db.commit()
    return {"veredicto": ev.verdict, "nota": ev.note, "casos": ev.cases}


@transform_router.post("/propuestas/{pid}/sombra")
def shadow_metrics(pid: str, db: Session = Depends(get_db), _: User = Depends(_tedit)):
    from app.services.discovery.evaluation import shadow

    ev = shadow(db, _proposal(db, pid))
    db.commit()
    return {"revisados": ev.cases, "aceptacion": ev.acceptance, "detalle": ev.metrics}


@transform_router.post("/propuestas/{pid}/medir")
def measure(pid: str, db: Session = Depends(get_db), _: User = Depends(_tedit)):
    from app.services.discovery.evaluation import impact

    p = _proposal(db, pid)
    res = impact(db, p)
    p.kpis_medidos = res
    db.commit()
    return res


@transform_router.get("/impacto")
def impact_list(db: Session = Depends(get_db), _: User = Depends(_tview)):
    from app.services.discovery.proposals import proposal_out

    rows = (db.query(TransformationProposal).filter(TransformationProposal.deployed_at.isnot(None))
            .order_by(TransformationProposal.deployed_at.desc()).all())
    return [proposal_out(db, p) for p in rows]
