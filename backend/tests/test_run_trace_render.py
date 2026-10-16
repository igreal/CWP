"""Render y persistencia de la traza de ciclo, sin base de datos."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.core.config import settings
from app.services.mcp_artifacts import CONTENT_B64_KEY
from app.services.run_file_storage import reset_run_file_storage
from app.services.run_trace_service import (
    TRACE_RESULT_MAX_CHARS,
    _clip_text,
    _render_txt,
    _sanitize_args,
    has_run_trace,
    load_trace,
    record_advance_start,
    record_llm_round,
    record_tool_io,
    trace_download_filename,
    trace_storage_ref,
)


@pytest.fixture(autouse=True)
def memory_storage(monkeypatch):
    monkeypatch.setattr(settings, "RUN_FILES_BACKEND", "memory")
    reset_run_file_storage()
    yield
    reset_run_file_storage()


def _run(**overrides):
    agent = SimpleNamespace(name="Agente Trazabilidad", slug="agente_traza")
    base = dict(
        id="aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
        correlation_id="corr-traza-1",
        agent_id="agent-1",
        agent=agent,
        status="waiting_input",
        dry_run=False,
        turns_used=1,
        max_turns=10,
        created_by=None,
        created_at=None,
        updated_at=None,
        finished_at=None,
        last_error=None,
        summary=None,
        context={"fecha_ciclo": "2026-09-01"},
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def test_render_txt_includes_mission_prompt_and_tools():
    run = _run()
    data = {
        "version": 1,
        "run": {"id": run.id, "correlation_id": run.correlation_id},
        "snapshot": {
            "mission": "Ejecutar el proceso de ensayo de trazabilidad.",
            "skills": [{"name": "Skill de ensayo"}],
        },
        "advances": [
            {
                "seq": 1,
                "at": "2026-09-08T10:00:00",
                "event": {"type": "start", "message": "ciclo mensual"},
                "system_prompt": "Misión:\nEjecutar el proceso de ensayo de trazabilidad.",
                "tools_offered": [{"name": "solicitar_datos", "description": "Pide datos"}],
                "rounds": [
                    {
                        "turn": 1,
                        "latency_ms": 12,
                        "at": "2026-09-08T10:00:01",
                        "model": "gpt-test",
                        "usage": {"total_tokens": 18},
                        "assistant": {"tool_calls": [{"name": "solicitar_datos"}]},
                        "tools": [
                            {
                                "name": "solicitar_datos",
                                "args": {"peticiones": [{"key": "fecha_ciclo"}]},
                                "result": {"ok": True},
                                "paso": 2,
                            }
                        ],
                    }
                ],
            }
        ],
        "human_events": [{"kind": "input", "values": {"fecha_ciclo": "2026-09-01"}}],
        "errors": [],
    }
    txt = _render_txt(data, run, [], [])
    assert "Kiril · TRAZABILIDAD DE CICLO" in txt
    assert "corr-traza-1" in txt
    assert "Ejecutar el proceso de ensayo de trazabilidad." in txt
    assert "solicitar_datos" in txt
    assert "ciclo mensual" in txt
    assert "2026-09-01" in txt
    assert trace_download_filename(run) == "trazabilidad-corr-traza-1.txt"


def test_sanitize_hides_binary_args_and_clip_marks_overflow():
    hidden = _sanitize_args({CONTENT_B64_KEY: "AAAA", "ruta": "normativa/x.md"})
    assert hidden[CONTENT_B64_KEY] == "<omitido>"
    assert hidden["ruta"] == "normativa/x.md"
    short, truncated = _clip_text("hola")
    assert short == "hola" and truncated is False
    long, truncated = _clip_text("x" * (TRACE_RESULT_MAX_CHARS + 10))
    assert truncated is True
    assert "truncado" in long


def test_incremental_trace_roundtrip_in_memory():
    run = _run()
    assert has_run_trace(run) is False
    record_advance_start(
        run,
        event={"type": "start"},
        system_prompt="SYSTEM: misión de prueba",
        tools=[{"type": "function", "function": {"name": "solicitar_datos", "description": "pide"}}],
    )
    msg = SimpleNamespace(
        content=None,
        tool_calls=[
            SimpleNamespace(
                id="call_1",
                function=SimpleNamespace(name="solicitar_datos", arguments='{"peticiones":[]}'),
            )
        ],
    )
    record_llm_round(run, SimpleNamespace(usage=None), msg, latency_ms=9)
    record_tool_io(
        run,
        name="solicitar_datos",
        args={"peticiones": []},
        result='{"ok": true}',
        duration_ms=3,
        paso=2,
    )
    assert has_run_trace(run) is True
    data = load_trace(run)
    assert data is not None
    assert data["advances"][0]["system_prompt"] == "SYSTEM: misión de prueba"
    assert data["advances"][0]["tools_offered"][0]["name"] == "solicitar_datos"
    assert data["advances"][0]["rounds"][0]["tools"][0]["name"] == "solicitar_datos"
    assert data["advances"][0]["rounds"][0]["tools"][0]["paso"] == 2
    assert trace_storage_ref(run.id).endswith("/trace.json")
