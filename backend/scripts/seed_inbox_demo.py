#!/usr/bin/env python3
"""Inbox demo + trazas de auditoría iniciales (consulta de activos · 796-404).

Solo para talleres demo. No se ejecuta en el arranque normal; usar:
  KIRIL_SEED_INBOX_DEMO=1 python scripts/seed_inbox_demo.py
"""
from __future__ import annotations

import os
import sys
from datetime import datetime
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from app.core.database import SessionLocal
from app.models.agent import Agent
from app.models.audit_event import AuditEvent
from app.models.inbox_item import InboxItem
from app.services.inbox_helpers import DEMO_AUDIT_CORRELATION_IDS, DEMO_INBOX_SLUGS

INBOX_ITEMS = [
    {
        "slug": "npl-demo",
        "item_type": "proc",
        "agent_slug": "chatbot_npl",
        "icon": "💬",
        "icon_class": "ii-proc",
        "title": "Consulta activo 796-404 · demo",
        "description": "Estado + ocupación + expedientes · sesión de prueba",
        "when_label": "hoy 09:41",
        "correlation_id": "krl-2026-0618-0041",
        "routing_users": ["isabel", "jorge"],
        "process_status": "complete",
        "resolved": True,
    },
    {
        "slug": "npl-readme",
        "item_type": "res",
        "agent_slug": "chatbot_npl",
        "icon": "📋",
        "icon_class": "ii-res",
        "title": "Mario registrado · Consulta de Activos",
        "description": "4 MCP · 5 capacidades · 4 documentos · agente operativo",
        "when_label": "18/06",
        "correlation_id": "krl-npl-init",
        "routing_users": ["jorge"],
        "process_status": None,
        "resolved": True,
        "scope": ["Aliseda", "Anticipa"],
    },
]

AUDIT_SEED = [
    {
        "t": "09:41:02",
        "who": "I. García",
        "action": "consulta · estado activo",
        "detail": "796-404 · tools activos+prinex",
        "result": "OK",
    },
    {
        "t": "09:41:20",
        "who": "I. García",
        "action": "consulta · ocupación",
        "detail": "796-404 · get_posesion · PII enmascarada",
        "result": "OK",
    },
    {
        "t": "09:41:39",
        "who": "I. García",
        "action": "consulta · expedientes",
        "detail": "796-404 · list_expedientes_sae",
        "result": "OK",
    },
    {
        "t": "09:42:05",
        "who": "I. García",
        "action": "consulta · fuera de ámbito",
        "detail": "clima · sin lectura MCP",
        "result": "Rechazado",
    },
]

CORRELATION_DEMO = "krl-2026-0618-0041"


def _parse_time(t: str, base: datetime) -> datetime:
    h, m, s = (int(x) for x in t.split(":"))
    return base.replace(hour=h, minute=m, second=s, microsecond=0)


def main() -> None:
    if os.environ.get("KIRIL_SEED_INBOX_DEMO") != "1":
        print(
            "Omitido: define KIRIL_SEED_INBOX_DEMO=1 para sembrar fixtures de inbox demo. "
            f"Slugs: {', '.join(sorted(DEMO_INBOX_SLUGS))}"
        )
        return

    db = SessionLocal()
    try:
        agent = db.query(Agent).filter(Agent.slug == "chatbot_npl").first()
        if not agent:
            print("Seed inbox: agente chatbot_npl no encontrado — omitiendo")
            return

        items_created = 0
        for spec in INBOX_ITEMS:
            if db.query(InboxItem).filter(InboxItem.slug == spec["slug"]).first():
                continue
            db.add(
                InboxItem(
                    slug=spec["slug"],
                    item_type=spec["item_type"],
                    agent_id=agent.id,
                    icon=spec["icon"],
                    icon_class=spec["icon_class"],
                    title=spec["title"],
                    description=spec["description"],
                    when_label=spec["when_label"],
                    correlation_id=spec["correlation_id"],
                    routing_users=spec["routing_users"],
                    process_status=spec.get("process_status"),
                    resolved=spec.get("resolved", False),
                    scope=spec.get("scope"),
                )
            )
            items_created += 1

        audit_created = 0
        if not db.query(AuditEvent).filter(AuditEvent.correlation_id == CORRELATION_DEMO).first():
            base_day = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            for row in AUDIT_SEED:
                db.add(
                    AuditEvent(
                        correlation_id=CORRELATION_DEMO,
                        actor_type="user",
                        actor_label=row["who"],
                        action=row["action"],
                        detail=row["detail"],
                        result=row["result"],
                        agent_id=agent.id,
                        created_at=_parse_time(row["t"], base_day),
                    )
                )
                audit_created += 1

        db.commit()
        print(f"Seed inbox: {items_created} items, {audit_created} eventos auditoría")
    finally:
        db.close()


if __name__ == "__main__":
    main()
