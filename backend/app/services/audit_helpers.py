"""Filtros y utilidades para eventos de auditoría."""
from __future__ import annotations

from sqlalchemy import or_
from sqlalchemy.orm import Query

from app.core.sql_compat import ci_like
from app.models.audit_event import AuditEvent

CHAT_ERROR_CODES = ("CHAT_001", "CHAT_002", "CHAT_003", "CHAT_004")


def is_chat_audit_error(event: AuditEvent) -> bool:
    """True si el evento es un fallo del motor conversacional."""
    if (event.result or "").strip() != "Error":
        return False
    action = (event.action or "").lower()
    detail = (event.detail or "").upper()
    if any(code in detail for code in CHAT_ERROR_CODES):
        return True
    if "motor no disponible" in action:
        return True
    return event.actor_type == "agent" and action.startswith("consulta")


def apply_chat_errors_filter(query: Query) -> Query:
    """Restringe la consulta a errores de chat (motor MCP/LLM)."""
    detail_filters = [ci_like(AuditEvent.detail, f"%{code}%") for code in CHAT_ERROR_CODES]
    return query.filter(
        AuditEvent.result == "Error",
        or_(
            ci_like(AuditEvent.action, "%motor no disponible%"),
            ci_like(AuditEvent.action, "consulta%"),
            *detail_filters,
        ),
    )