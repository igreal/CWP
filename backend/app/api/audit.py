from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_page_view
from app.models.audit_event import AuditEvent
from app.schemas.inbox import AuditEventOut
from app.services.audit_helpers import apply_chat_errors_filter

router = APIRouter()


def _time_label(dt) -> str:
    return dt.strftime("%H:%M:%S")


@router.get("/events", response_model=list[AuditEventOut])
async def list_audit_events(
    limit: int = Query(100, ge=1, le=500),
    chat_errors_only: bool = Query(
        False,
        description="Si true, solo errores del motor conversacional.",
    ),
    db: Session = Depends(get_db),
    _user=Depends(require_page_view("auditoria")),
):
    query = db.query(AuditEvent).order_by(AuditEvent.created_at.desc())
    if chat_errors_only:
        query = apply_chat_errors_filter(query)
    rows = query.limit(limit).all()
    return [
        AuditEventOut(
            id=r.id,
            correlation_id=r.correlation_id,
            actor_label=r.actor_label,
            action=r.action,
            detail=r.detail,
            result=r.result,
            time_label=_time_label(r.created_at),
            created_at=r.created_at,
        )
        for r in rows
    ]
