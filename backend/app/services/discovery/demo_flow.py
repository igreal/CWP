"""Recorrido completo de demostración con la empresa ficticia (sin LLM: reproducible y rápido).

1. Crea la organización de demo (unidades, puestos, personas y el proceso oficial FAC-PROV).
2. Crea la campaña con su base legal de ejemplo y la fuente de demostración, y la arranca.
3. Sincroniza, clasifica con reglas y simula el etiquetado humano con la clase verdadera.
4. Reentrena el modelo, analiza (casos, conformidad, hallazgos, oportunidades) y documenta.
5. Opcional: prepara propuestas para las mejores oportunidades (quedan pendientes de una persona).
"""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models.discovery import DiscoveryCampaign, DiscoveryOpportunity, DiscoverySource


def run_demo(db: Session, user: Any, *, casos: int = 160, dias: int = 120, mejora_desde_dias: int = 20,
             etiquetas: int = 40, con_propuestas: bool = True) -> dict[str, Any]:
    from app.services.discovery import classify, pipeline, proposals
    from app.services.discovery.ingest import sync_campaign

    camp = pipeline.create_demo(db, getattr(user, "id", None), days=dias, cases=casos,
                                improvement_days=mejora_desde_dias)
    db.commit()
    camp = db.get(DiscoveryCampaign, camp.id)
    pipeline.start(db, camp)
    db.commit()
    sync = sync_campaign(db, camp)
    camp = db.get(DiscoveryCampaign, camp.id)
    classify.classify_campaign(db, camp, use_llm=False)
    labeled = pipeline.simulate_labels(db, camp, n=etiquetas, user_id=getattr(user, "id", None))
    classify.retrain(db, camp)
    db.commit()
    result = pipeline.analyze(db, camp, use_llm=False)
    created = []
    if con_propuestas:
        for opp in (db.query(DiscoveryOpportunity).filter(DiscoveryOpportunity.campaign_id == camp.id,
                                                          DiscoveryOpportunity.status == "detectada")
                    .order_by(DiscoveryOpportunity.score.desc()).limit(3)):
            try:
                p = proposals.create_proposal(db, proposals.draft_from_opportunity(db, opp), opportunity=opp,
                                              campaign=camp, created_by="motor")
                created.append(p.code)
            except proposals.ProposalError:
                continue
        db.commit()
    return {"campana_id": camp.id, "sincronizacion": sync, "etiquetas": labeled,
            "calidad": result.get("calidad"), "mineria": result.get("mineria"),
            "hallazgos": result.get("hallazgos"), "oportunidades": result.get("oportunidades"),
            "propuestas": created}


def demo_deploy_date(db: Session, campaign_id: str | None):
    """En la demo, la fuente ficticia ya trae casos «mejorados» en los últimos N días: el despliegue
    se fecha al inicio de esa ventana para que la medición de impacto tenga antes y después."""
    from datetime import datetime, timedelta

    if not campaign_id:
        return None
    src = (db.query(DiscoverySource).filter(DiscoverySource.campaign_id == campaign_id,
                                            DiscoverySource.kind == "demo").first())
    days = int((src.config or {}).get("mejora_desde_dias") or 0) if src else 0
    return datetime.utcnow() - timedelta(days=days) if days else None
