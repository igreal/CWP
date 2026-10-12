"""Orquestación de una campaña: arranque (puerta legal), ciclo completo, ticker y retención.

Ciclo: sincronizar fuentes → clasificar → (puerta de calidad) → minar → hallazgos →
oportunidades → regresiones de lo desplegado → documentación → encargos a los agentes.
"""
from __future__ import annotations

import contextvars
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logger import get_logger
from app.models.discovery import (
    CAMPAIGN_ACTIVE,
    CAMPAIGN_CLOSED,
    CAMPAIGN_CONTINUOUS,
    CAMPAIGN_DRAFT,
    CAMPAIGN_PAUSED,
    CAMPAIGN_RUNNING,
    CONTENT_LEVELS,
    DiscoveryArtifact,
    DiscoveryCampaign,
    DiscoveryEvent,
    DiscoverySource,
)

logger = get_logger(__name__)

_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="cwp-spider")
_inflight: set[str] = set()
_lock = threading.Lock()


class CampaignError(ValueError):
    pass


# ─────────────────────────── puerta legal y estados ───────────────────────────


def legal_issues(campaign: DiscoveryCampaign) -> list[str]:
    legal = campaign.legal or {}
    out = []
    if not str(legal.get("eipd_ref") or "").strip():
        out.append("Falta la referencia de la evaluación de impacto (EIPD)")
    if not str(legal.get("aprobado_por") or "").strip():
        out.append("Falta quién aprueba la campaña (responsable de protección de datos o dirección)")
    if not legal.get("informacion_plantilla"):
        out.append("Falta confirmar que se ha informado a la plantilla")
    if campaign.content_level not in CONTENT_LEVELS:
        out.append("Nivel de contenido no válido")
    if not campaign.sources:
        out.append("La campaña no tiene fuentes")
    return out


def start(db: Session, campaign: DiscoveryCampaign, *, continuous: bool = False) -> DiscoveryCampaign:
    issues = legal_issues(campaign)
    if issues:
        raise CampaignError("No se puede arrancar la campaña:\n- " + "\n- ".join(issues))
    if campaign.status == CAMPAIGN_CLOSED:
        raise CampaignError("La campaña está cerrada")
    campaign.status = CAMPAIGN_CONTINUOUS if continuous else CAMPAIGN_RUNNING
    campaign.started_at = campaign.started_at or datetime.utcnow()
    legal = dict(campaign.legal or {})
    legal.setdefault("aprobado_en", datetime.utcnow().isoformat(timespec="seconds"))
    campaign.legal = legal
    db.flush()
    return campaign


def pause(db: Session, campaign: DiscoveryCampaign) -> DiscoveryCampaign:
    if campaign.status not in CAMPAIGN_ACTIVE:
        raise CampaignError("Solo se pausa una campaña en curso")
    campaign.status = CAMPAIGN_PAUSED
    db.flush()
    return campaign


def close(db: Session, campaign: DiscoveryCampaign) -> DiscoveryCampaign:
    campaign.status = CAMPAIGN_CLOSED
    db.flush()
    return campaign


# ─────────────────────────── ciclo completo ───────────────────────────


def analyze(db: Session, campaign: DiscoveryCampaign, *, use_llm: bool = True, force: bool = False) -> dict[str, Any]:
    from app.services.discovery import classify, findings, mining, opportunities
    from app.services.discovery.evaluation import check_regressions
    from app.services.discovery.ingest import refresh_campaign_counts

    out: dict[str, Any] = {}
    out["clasificacion"] = classify.classify_campaign(db, campaign, use_llm=use_llm)
    q = classify.quality(db, campaign)
    out["calidad"] = q
    stats = dict(campaign.stats or {})
    stats["calidad"] = q
    campaign.stats = stats
    if not q["supera_puerta"] and not force:
        out["detenido"] = q["motivo"]
        refresh_campaign_counts(db, campaign)
        db.commit()
        return out
    out["mineria"] = mining.mine_campaign(db, campaign)
    out["hallazgos"] = findings.detect(db, campaign)
    out["oportunidades"] = opportunities.detect(db, campaign)
    out["regresiones"] = check_regressions(db, campaign)
    refresh_campaign_counts(db, campaign)
    db.commit()
    if (campaign.scope or {}).get("documentar", True):
        out["documentos"] = _document(db, campaign)
    if (campaign.scope or {}).get("orquestar_agentes", True):
        out["encargos"] = _dispatch_agents(db, campaign)
    db.commit()
    return out


def run(db: Session, campaign: DiscoveryCampaign, *, sync: bool = True, use_llm: bool = True) -> dict[str, Any]:
    from app.services.discovery.ingest import sync_campaign

    out: dict[str, Any] = {}
    if sync:
        out["sincronizacion"] = sync_campaign(db, campaign)
        campaign = db.get(DiscoveryCampaign, campaign.id)
    out.update(analyze(db, campaign, use_llm=use_llm))
    return out


def _document(db: Session, campaign: DiscoveryCampaign) -> list[str]:
    from app.services.discovery.documents import write_process_doc

    paths = []
    for gkey in ((campaign.stats or {}).get("analisis") or {}):
        try:
            paths.append(write_process_doc(db, campaign, gkey))
        except Exception as exc:  # noqa: BLE001 — la documentación no para el análisis
            logger.warning("Spider: no se pudo documentar el proceso", extra_data={"error": str(exc)})
    return paths


def _dispatch_agents(db: Session, campaign: DiscoveryCampaign) -> list[str]:
    """Si la unidad de Transformación está instalada, abre un expediente para el Analista."""
    from app.models.case import CASE_CLOSED, Case
    from app.models.user import User
    from app.services import case_service as CS
    from app.services.discovery.unit import installed_agents

    agents = installed_agents(db)
    analyst = agents.get("analista")
    if analyst is None or not analyst.enabled or not campaign.owner_user_id:
        return []
    ref = f"spider:campaign:{campaign.id}"
    open_case = (db.query(Case).filter(Case.origin_ref == ref, Case.status.notin_(CASE_CLOSED)).first())
    if open_case is not None:
        return [open_case.code]
    owner = db.get(User, campaign.owner_user_id)
    code = analyst.name.split()[0]
    try:
        case = CS.create_case(
            db, title=f"Spider · análisis de «{campaign.name}»", destination=code,
            request=(f"La campaña de descubrimiento «{campaign.name}» tiene un análisis nuevo. Revisa las actividades "
                     "sin nombrar o sin paso oficial, registra los hallazgos que falten y deja documentado el proceso "
                     "real. Después encarga al Arquitecto (DW-T3) las oportunidades con mayor puntuación."),
            expected="Resumen de hallazgos y oportunidades encargadas", owner_user=owner, created_by_user=owner,
            origin_kind="proceso", origin_ref=ref)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Spider: no se pudo abrir el expediente del Analista", extra_data={"error": str(exc)})
        return []
    campaign.case_id = case.id
    return [case.code]


# ─────────────────────────── ticker ───────────────────────────


def _due(campaign: DiscoveryCampaign, now: datetime) -> bool:
    interval = timedelta(seconds=max(60, int((campaign.scope or {}).get("intervalo_s") or settings.SPIDER_SYNC_INTERVAL_S)))
    return campaign.last_sync_at is None or now - campaign.last_sync_at >= interval


def _execute(tenant_id: str, campaign_id: str) -> None:
    from app.core.database import SessionLocal
    from app.core.tenancy import tenant_scope

    try:
        with tenant_scope(tenant_id):
            db = SessionLocal()
            try:
                c = db.get(DiscoveryCampaign, campaign_id)
                if c is not None and c.status in CAMPAIGN_ACTIVE:
                    run(db, c)
            except Exception as exc:  # noqa: BLE001
                db.rollback()
                logger.warning("Spider: fallo en el ciclo de la campaña", extra_data={"campaign": campaign_id,
                                                                                      "error": str(exc)}, exc_info=exc)
            finally:
                db.close()
    finally:
        with _lock:
            _inflight.discard(campaign_id)


def submit(campaign: DiscoveryCampaign) -> bool:
    """Lanza el ciclo en segundo plano (un hilo para todas las campañas)."""
    from app.core.tenancy import require_tenant_id

    with _lock:
        if campaign.id in _inflight:
            return False
        _inflight.add(campaign.id)
    ctx = contextvars.copy_context()
    _executor.submit(ctx.run, _execute, require_tenant_id(), campaign.id)
    return True


def is_running(campaign_id: str) -> bool:
    with _lock:
        return campaign_id in _inflight


def tick(db: Session, now: Optional[datetime] = None) -> int:
    if not settings.SPIDER_ENABLED:
        return 0
    now = now or datetime.utcnow()
    n = 0
    for c in db.query(DiscoveryCampaign).filter(DiscoveryCampaign.status.in_(CAMPAIGN_ACTIVE)).all():
        if _due(c, now) and submit(c):
            n += 1
    return n


# ─────────────────────────── retención ───────────────────────────


def purge_retention(db: Session, now: Optional[datetime] = None) -> int:
    """Borra eventos más antiguos que la retención de cada campaña, artefactos huérfanos y muestras."""
    now = now or datetime.utcnow()
    removed = 0
    for c in db.query(DiscoveryCampaign).all():
        days = int((c.scope or {}).get("retencion_dias") or 0)
        if days <= 0:
            continue
        cutoff = now - timedelta(days=days)
        removed += (db.query(DiscoveryEvent)
                    .filter(DiscoveryEvent.campaign_id == c.id, DiscoveryEvent.ts < cutoff)
                    .delete(synchronize_session=False))
        alive = db.query(DiscoveryEvent.artifact_id).filter(DiscoveryEvent.campaign_id == c.id)
        orphans = (db.query(DiscoveryArtifact)
                   .filter(DiscoveryArtifact.campaign_id == c.id, ~DiscoveryArtifact.id.in_(alive),
                           DiscoveryArtifact.last_modified < cutoff).all())
        for a in orphans:
            if a.content_ref:
                try:
                    Path(a.content_ref).unlink(missing_ok=True)
                except OSError:
                    pass
            db.delete(a)
        removed += len(orphans)
    db.flush()
    return removed


def delete_campaign(db: Session, campaign: DiscoveryCampaign) -> None:
    from app.services.discovery.ingest import _content_dir

    d = _content_dir(campaign.id)
    db.delete(campaign)
    db.flush()
    if d is not None and d.exists():
        shutil.rmtree(d, ignore_errors=True)


# ─────────────────────────── demostración ───────────────────────────


def create_demo(db: Session, owner_user_id: Optional[str], *, days: int = 120, cases: int = 160,
                improvement_days: int = 20) -> DiscoveryCampaign:
    from app.services.discovery.sources.demo import ensure_demo_org

    ensure_demo_org(db)
    camp = DiscoveryCampaign(
        name="Demostración · facturas de proveedor",
        description="Empresa ficticia: correo, SharePoint y Jira de la gestión de facturas de proveedor.",
        status=CAMPAIGN_DRAFT, content_level="metadatos", owner_user_id=owner_user_id,
        scope={
            "claves_correlacion": [
                {"nombre": "factura", "patron": r"F-\d{4}-\d{4}"},
                {"nombre": "solicitud_proveedor", "patron": r"SOL-PROV-\d{4}"},
            ],
            "dominios_internos": ["empresa.demo"],
            "retencion_dias": 365,
            "presupuesto_tokens": 300000,
            "min_etiquetas": 30,
            "umbral_precision": 0.85,
            "orquestar_agentes": False,
        },
        legal={"eipd_ref": "EIPD-DEMO-001", "aprobado_por": "Delegado de protección de datos (demo)",
               "informacion_plantilla": True, "notas": "Datos ficticios"},
    )
    db.add(camp)
    db.flush()
    db.add(DiscoverySource(campaign_id=camp.id, kind="demo", name="Empresa de demostración",
                           config={"casos": cases, "dias": days, "mejora_desde_dias": improvement_days, "seed": 7}))
    db.flush()
    return camp


def simulate_labels(db: Session, campaign: DiscoveryCampaign, n: int = 40, user_id: Optional[str] = None) -> int:
    """Demo: etiqueta artefactos con la clase verdadera que trae la fuente ficticia (meta.gt)."""
    from app.services.discovery.classify import label, labeling_queue

    done = 0
    for a in labeling_queue(db, campaign, limit=n):
        gt = (a.meta or {}).get("gt")
        if gt in ("entregable", "coordinacion", "produccion", "estado", "ruido"):
            label(db, campaign, a, gt, user_id)
            done += 1
    db.flush()
    return done
