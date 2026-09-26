"""Deployment LLM por llamada: no usa el de plataforma si el agente trae otro."""
from types import SimpleNamespace

from app.core.config import settings
from app.services.llm import foundry_client


class _FakeCompletions:
    def __init__(self, captured: dict):
        self.captured = captured

    def create(self, **kwargs):
        self.captured.update(kwargs)
        return SimpleNamespace(choices=[])


class _FakeChat:
    def __init__(self, captured: dict):
        self.completions = _FakeCompletions(captured)


class _FakeClient:
    def __init__(self, captured: dict):
        self.chat = _FakeChat(captured)


def test_chat_completion_uses_explicit_deployment(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(foundry_client, "get_azure_openai_client", lambda: _FakeClient(captured))
    monkeypatch.setattr(settings, "AZURE_OPENAI_DEPLOYMENT", "gpt-4.1-mini")
    foundry_client.chat_completion(
        [{"role": "user", "content": "hola"}],
        deployment="gpt-4.1",
        max_tokens=32,
    )
    assert captured["model"] == "gpt-4.1"
    assert captured["max_tokens"] == 32
    assert "max_completion_tokens" not in captured


def test_chat_completion_gpt5_uses_max_completion_tokens(monkeypatch):
    """Solo Azure distingue max_completion_tokens (GPT-5)."""
    captured: dict = {}
    monkeypatch.setattr(settings, "LLM_PROVIDER", "azure")
    monkeypatch.setattr(foundry_client, "get_azure_openai_client", lambda: _FakeClient(captured))
    monkeypatch.setattr(settings, "AZURE_OPENAI_DEPLOYMENT", "gpt-4.1-mini")
    foundry_client.chat_completion(
        [{"role": "user", "content": "hola"}],
        deployment="gpt-5.4-mini",
        max_tokens=64,
    )
    assert captured["model"] == "gpt-5.4-mini"
    assert captured["max_completion_tokens"] == 64
    assert "max_tokens" not in captured


def test_chat_completion_falls_back_to_platform_deployment(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(foundry_client, "get_azure_openai_client", lambda: _FakeClient(captured))
    monkeypatch.setattr(settings, "AZURE_OPENAI_DEPLOYMENT", "gpt-4.1-mini")
    foundry_client.chat_completion([{"role": "user", "content": "hola"}])
    assert captured["model"] == "gpt-4.1-mini"


def test_local_provider_always_uses_max_tokens(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(settings, "LLM_PROVIDER", "ollama")
    monkeypatch.setattr(foundry_client, "get_azure_openai_client", lambda: _FakeClient(captured))
    foundry_client.chat_completion(
        [{"role": "user", "content": "hola"}],
        deployment="gpt-oss:120b",
        max_tokens=64,
    )
    assert captured["model"] == "gpt-oss:120b"
    assert captured["max_tokens"] == 64
    assert "max_completion_tokens" not in captured


def test_strip_reasoning_removes_think_blocks():
    assert foundry_client.strip_reasoning("<think>pienso</think>\nHola") == "Hola"
    assert foundry_client.strip_reasoning("Hola") == "Hola"
    assert foundry_client.strip_reasoning("Hola <think>sin cerrar") == "Hola "


def test_ollama_client_uses_base_url(monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "ollama")
    monkeypatch.setattr(settings, "LLM_BASE_URL", "http://ollama:11434/v1/")
    monkeypatch.setattr(settings, "AZURE_OPENAI_DEPLOYMENT", "gpt-oss:120b")
    foundry_client.reset_llm_client()
    try:
        client = foundry_client.get_llm_client()
        assert client is not None
        assert str(client.base_url).rstrip("/") == "http://ollama:11434/v1"
        assert foundry_client.llm_status()["provider"] == "ollama"
    finally:
        foundry_client.reset_llm_client()
