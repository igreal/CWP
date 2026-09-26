"""Tests merge response_config (sync vs consola)."""
from app.services.presentation_config import DEFAULT_RESPONSE_CONFIG, merge_response_config


def test_merge_preserves_console_mode():
    existing = {"mode": "prose", "presentation_tools": ["list_expedientes_sae"]}
    script = {**DEFAULT_RESPONSE_CONFIG, "mode": "hybrid"}
    merged = merge_response_config(existing, script)
    assert merged["mode"] == "prose"
    assert merged["presentation_tools"] == ["list_expedientes_sae"]


def test_merge_applies_script_defaults_when_empty():
    merged = merge_response_config(None, {"mode": "hybrid", "show_trace_in_html": False})
    assert merged["mode"] == "hybrid"
    assert merged["show_trace_in_html"] is False
