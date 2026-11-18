#!/usr/bin/env python3
"""Elimina fixtures de demo del inbox y trazas de auditoría asociadas."""
from __future__ import annotations

import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from sqlalchemy import or_

from app.core.database import SessionLocal
from app.models.audit_event import AuditEvent
from app.models.conversation import ConversationSession
from app.models.inbox_item import InboxItem
from app.services.inbox_helpers import DEMO_AUDIT_CORRELATION_IDS, DEMO_INBOX_SLUGS


def clean_inbox_demo_fixtures(db) -> dict[str, int]:
    demo_items = db.query(InboxItem).filter(InboxItem.slug.in_(DEMO_INBOX_SLUGS)).all()
    session_ids = [item.session_id for item in demo_items if item.session_id]

    audit_filters = [AuditEvent.correlation_id.in_(DEMO_AUDIT_CORRELATION_IDS)]
    if session_ids:
        audit_filters.append(AuditEvent.session_id.in_(session_ids))
    audit_deleted = db.query(AuditEvent).filter(or_(*audit_filters)).delete(synchronize_session=False)

    items_deleted = (
        db.query(InboxItem).filter(InboxItem.slug.in_(DEMO_INBOX_SLUGS)).delete(synchronize_session=False)
    )

    sessions_deleted = 0
    if session_ids:
        sessions_deleted = (
            db.query(ConversationSession)
            .filter(ConversationSession.id.in_(session_ids))
            .delete(synchronize_session=False)
        )

    db.commit()
    return {
        "inbox_items": items_deleted,
        "audit_events": audit_deleted,
        "sessions": sessions_deleted,
    }


def main() -> None:
    db = SessionLocal()
    try:
        result = clean_inbox_demo_fixtures(db)
        print(
            "Fixtures demo eliminados: "
            f"{result['inbox_items']} inbox, "
            f"{result['audit_events']} auditoría, "
            f"{result['sessions']} sesiones vinculadas"
        )
    finally:
        db.close()


if __name__ == "__main__":
    from app.services.tenant_service import default_tenant_scope

    with default_tenant_scope():
        main()
