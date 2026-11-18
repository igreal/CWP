"""Tests filtros de auditoría."""
from __future__ import annotations

from app.models.audit_event import AuditEvent
from app.services.audit_helpers import is_chat_audit_error


def _event(**kwargs) -> AuditEvent:
    base = {
        "correlation_id": "corr-1",
        "actor_type": "agent",
        "actor_label": "Mario",
        "action": "consulta · motor no disponible",
        "detail": "CHAT_001 · NameError: foo",
        "result": "Error",
    }
    base.update(kwargs)
    return AuditEvent(**base)


def test_is_chat_audit_error_true_for_motor_failure():
    assert is_chat_audit_error(_event()) is True


def test_is_chat_audit_error_false_for_ok_consulta():
    ev = _event(
        action="consulta · Azure OpenAI + MCP",
        detail="— · activos · search_activos",
        result="OK",
    )
    assert is_chat_audit_error(ev) is False


def test_is_chat_audit_error_true_for_chat_code_in_detail():
    ev = _event(action="consulta · Azure OpenAI + MCP", detail="CHAT_002 · connection refused")
    assert is_chat_audit_error(ev) is True
