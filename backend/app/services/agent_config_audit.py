"""Auditoría de cambios de configuración de agentes."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.services.inbox_service import record_audit


def audit_agent_config(
    db: Session,
    *,
    action: str,
    agent_id: str | None,
    actor_label: str,
    slug: str,
    detail: str | None = None,
) -> None:
    ts = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    record_audit(
        db,
        correlation_id=f"cfg-agent-{slug}-{ts}",
        actor_type="user",
        actor_label=actor_label,
        action=action,
        detail=detail,
        result="OK",
        agent_id=agent_id,
    )
    db.commit()
