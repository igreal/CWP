"""Límites de tokens y tools: settings + override por checkpoint_config."""
from types import SimpleNamespace

import pytest

from app.core.config import Settings, settings
from app.services.llm.agent_limits import (
    chat_max_tokens,
    chat_max_tool_rounds,
    chat_max_tools_per_round,
    run_max_rounds_per_advance,
)


@pytest.fixture(autouse=True)
def _ignore_ajustes_overlay(monkeypatch):
    monkeypatch.setattr(
        "app.services.platform_runtime_settings._cached_overrides",
        lambda db=None: {},
    )


def test_code_default_rounds_per_advance_is_twenty():
    assert Settings.model_fields["RUNS_MAX_ROUNDS_PER_ADVANCE"].default == 20


def test_limits_fall_back_to_settings():
    agent = SimpleNamespace(checkpoint_config=None)
    assert chat_max_tokens(agent) == settings.CHAT_LLM_MAX_TOKENS
    assert chat_max_tool_rounds(agent) == settings.CHAT_LLM_MAX_TOOL_ROUNDS
    assert chat_max_tools_per_round(agent) == settings.CHAT_LLM_MAX_TOOLS_PER_ROUND
    assert run_max_rounds_per_advance(agent) == settings.RUNS_MAX_ROUNDS_PER_ADVANCE


def test_limits_read_checkpoint_config():
    agent = SimpleNamespace(
        checkpoint_config={
            "max_tokens": 2500,
            "max_tool_rounds": 12,
            "max_tools_per_round": 4,
            "max_rounds_per_advance": 6,
        }
    )
    assert chat_max_tokens(agent) == 2500
    assert chat_max_tool_rounds(agent) == 12
    assert chat_max_tools_per_round(agent) == 4
    assert run_max_rounds_per_advance(agent) == 6


def test_limits_reject_garbage():
    agent = SimpleNamespace(
        checkpoint_config={"max_tokens": "no", "max_tool_rounds": 0, "max_rounds_per_advance": 1}
    )
    assert chat_max_tokens(agent) == settings.CHAT_LLM_MAX_TOKENS
    assert chat_max_tool_rounds(agent) == settings.CHAT_LLM_MAX_TOOL_ROUNDS
    # Por debajo del mínimo (3) gana el default: un límite de 1 ronda no deja trabajar.
    assert run_max_rounds_per_advance(agent) == settings.RUNS_MAX_ROUNDS_PER_ADVANCE


def test_normalize_llm_deployment_empty_is_platform():
    from app.services.llm.agent_limits import normalize_llm_deployment

    assert normalize_llm_deployment(None) is None
    assert normalize_llm_deployment("") is None
    assert normalize_llm_deployment("  gpt-4.1-mini ") == "gpt-4.1-mini"


def test_normalize_llm_deployment_rejects_junk():
    from app.services.llm.agent_limits import normalize_llm_deployment

    with pytest.raises(ValueError, match="deployment válido"):
        normalize_llm_deployment("gpt 4")
    with pytest.raises(ValueError, match="deployment válido"):
        normalize_llm_deployment("../secret")


def test_normalize_llm_deployment_accepts_ollama_tags():
    from app.services.llm.agent_limits import normalize_llm_deployment

    assert normalize_llm_deployment("gpt-oss:120b") == "gpt-oss:120b"
    assert normalize_llm_deployment("qwen3:30b-a3b") == "qwen3:30b-a3b"
    assert normalize_llm_deployment("hf.co/org/modelo:Q4_K_M") == "hf.co/org/modelo:Q4_K_M"


def test_resolve_llm_deployment_prefers_agent(monkeypatch):
    from app.services.llm.agent_limits import resolve_llm_deployment

    monkeypatch.setattr(settings, "AZURE_OPENAI_DEPLOYMENT", "gpt-4.1-mini")
    assert resolve_llm_deployment(None) == "gpt-4.1-mini"
    assert resolve_llm_deployment(SimpleNamespace(llm_deployment=None)) == "gpt-4.1-mini"
    assert resolve_llm_deployment(SimpleNamespace(llm_deployment="gpt-4.1")) == "gpt-4.1"


def test_rounds_per_advance_clamped_to_ceiling():
    agent = SimpleNamespace(checkpoint_config={"max_rounds_per_advance": 500})
    assert run_max_rounds_per_advance(agent) == settings.RUNS_MAX_ROUNDS_PER_ADVANCE_MAX
