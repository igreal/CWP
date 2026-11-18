"""CWP 3.1: IA en la nube (LLM_PROVIDER=cloud) sin servidor local.

Proveedores desde el entorno, modelo por defecto, remapeo de referencias locales heredadas,
parámetros que abaratan las llamadas, firmas de razonamiento de Gemini y modelo de reserva.
Ninguna prueba llama a una API real.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.core.config import Settings, settings
from app.services.llm import foundry_client, llm_router


# ─── configuración ───


def test_settings_cloud_mode():
    s = Settings(LLM_PROVIDER="cloud", GEMINI_API_KEY="g-key", DASHSCOPE_API_KEY="q-key",
                 LLM_DEFAULT_REF="qwen:qwen3.8-flash", JWT_SECRET="x" * 40)
    assert s.llm_is_cloud and not s.llm_is_azure
    assert s.cloud_api_keys == {"gemini": "g-key", "qwen": "q-key"}
    # el resto del código lee el «modelo por defecto» de AZURE_OPENAI_DEPLOYMENT
    assert s.llm_default_model == "qwen:qwen3.8-flash"
    assert s.llm_configured


def test_settings_cloud_without_keys_is_not_configured():
    s = Settings(LLM_PROVIDER="cloud", GEMINI_API_KEY="", QWEN_API_KEY="", OPENROUTER_API_KEY="",
                 JWT_SECRET="x" * 40)
    assert s.llm_is_cloud and not s.llm_configured


def test_presets_have_cheap_models_with_prices():
    for slug, cheap in (("gemini", "gemini-3.1-flash-lite"), ("qwen", "qwen3.8-flash")):
        ids = {m["id"]: m for m in llm_router.PRESETS[slug]["models"]}
        assert cheap in ids
        assert ids[cheap]["input_per_1m"] < 0.5 and ids[cheap]["output_per_1m"] < 2


def test_split_ref_static():
    assert llm_router.split_ref_static("gemini:gemini-3.1-flash-lite") == ("gemini", "gemini-3.1-flash-lite")
    assert llm_router.split_ref_static("gpt-oss:120b") == (None, "gpt-oss:120b")


# ─── proveedores en BD (transacción descartada al final) ───


@pytest.fixture()
def cloud_db(monkeypatch):
    from app.core.database import SessionLocal
    from app.core.tenancy import system_scope

    with system_scope():
        db = SessionLocal()
        monkeypatch.setattr(db, "commit", db.flush)  # nada sale de esta prueba
        monkeypatch.setattr(settings, "LLM_PROVIDER", "cloud")
        monkeypatch.setattr(settings, "GEMINI_API_KEY", "g-test")
        monkeypatch.setattr(settings, "QWEN_API_KEY", "q-test")
        monkeypatch.setattr(settings, "OPENROUTER_API_KEY", "")
        monkeypatch.setattr(settings, "LLM_DEFAULT_REF", "gemini:gemini-3.1-flash-lite")
        try:
            yield db
        finally:
            db.rollback()
            db.close()
            llm_router.reset_clients()
            llm_router._provider_slugs_cache = (0.0, set())


def test_ensure_cloud_providers(cloud_db):
    from app.models.tenant import LlmProvider

    db = cloud_db
    local = db.query(LlmProvider).filter(LlmProvider.slug == "local").first()
    if local is None:
        db.add(LlmProvider(slug="local", name="Servidor local", kind="openai", preset="local",
                           base_url="http://ollama:11434/v1", models=[{"id": "gpt-oss:120b"}], extra={},
                           enabled=True, is_default=True))
        db.flush()

    active = llm_router.ensure_cloud_providers(db)
    assert set(active) == {"gemini", "qwen"}

    gem = db.query(LlmProvider).filter(LlmProvider.slug == "gemini").one()
    qwen = db.query(LlmProvider).filter(LlmProvider.slug == "qwen").one()
    local = db.query(LlmProvider).filter(LlmProvider.slug == "local").one()
    assert gem.is_default and gem.enabled and not qwen.is_default
    assert gem.models[0]["id"] == "gemini-3.1-flash-lite"
    assert llm_router.provider_api_key(gem) == "g-test"
    assert gem.extra["request"]["reasoning_effort"] == "low"
    assert qwen.extra["request"]["extra_body"]["enable_thinking"] is False
    assert gem.extra["max_tokens_floor"] >= 1024
    assert not local.enabled and not local.is_default

    # idempotente: segunda pasada no duplica modelos
    llm_router.ensure_cloud_providers(db)
    ids = [m["id"] for m in db.query(LlmProvider).filter(LlmProvider.slug == "gemini").one().models]
    assert len(ids) == len(set(ids))

    # referencias heredadas del ZGX → modelo predeterminado en la nube
    llm_router._provider_slugs_cache = (0.0, set())
    for legacy in ("local:gpt-oss:120b", "gpt-oss:120b"):
        r = llm_router.resolve(db, legacy)
        assert r.ref == "gemini:gemini-3.1-flash-lite", legacy
        assert r.provider.slug == "gemini"
    # un modelo explícito de otro proveedor con clave se respeta
    assert llm_router.resolve(db, "qwen:qwen3.8-flash").ref == "qwen:qwen3.8-flash"


def test_default_moves_to_provider_with_key(cloud_db, monkeypatch):
    from app.models.tenant import LlmProvider

    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    monkeypatch.setattr(settings, "LLM_DEFAULT_REF", "gemini:gemini-3.1-flash-lite")
    llm_router.ensure_cloud_providers(cloud_db)
    qwen = cloud_db.query(LlmProvider).filter(LlmProvider.slug == "qwen").one()
    assert qwen.is_default


# ─── llamada: parámetros, suelo de tokens y firmas ───


class _FakeCompletions:
    def __init__(self, fail_with: Exception | None = None):
        self.calls: list[dict] = []
        self.fail_with = fail_with

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.fail_with is not None:
            raise self.fail_with
        msg = SimpleNamespace(content="OK", tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)], usage=None, model=kwargs["model"])


def _fake_provider(slug: str, extra: dict) -> SimpleNamespace:
    base = llm_router.PRESETS[slug]["base_url"]
    return SimpleNamespace(slug=slug, preset=slug, kind="openai", base_url=base, extra=extra, id=1, updated_at=0)


def _resolved(slug: str, model: str, extra: dict) -> llm_router.ResolvedModel:
    return llm_router.ResolvedModel(ref=f"{slug}:{model}", model=model, provider=_fake_provider(slug, extra))


def test_complete_applies_request_extras_and_floor(monkeypatch):
    comp = _FakeCompletions()
    monkeypatch.setattr(llm_router, "client_for", lambda p: SimpleNamespace(chat=SimpleNamespace(completions=comp)))
    res = _resolved("gemini", "gemini-3.1-flash-lite",
                    {"request": {"reasoning_effort": "low"}, "max_tokens_floor": 4096})
    foundry_client._complete(res, [{"role": "user", "content": "hola"}], tools=None, tool_choice="auto",
                             temperature=0, max_tokens=600, deployment=None)
    kw = comp.calls[0]
    assert kw["reasoning_effort"] == "low"
    assert kw["max_tokens"] == 4096  # el razonamiento no deja la respuesta vacía
    assert kw["model"] == "gemini-3.1-flash-lite"

    res = _resolved("qwen", "qwen3.8-flash", {"request": {"extra_body": {"enable_thinking": False}}})
    foundry_client._complete(res, [{"role": "user", "content": "hola"}], tools=None, tool_choice="auto",
                             temperature=0, max_tokens=600, deployment=None)
    kw = comp.calls[1]
    assert kw["extra_body"] == {"enable_thinking": False} and kw["max_tokens"] == 600


def test_tool_call_payload_keeps_gemini_signature():
    tc = SimpleNamespace(id="c1", function=SimpleNamespace(name="buscar", arguments="{}"),
                         extra_content={"google": {"thought_signature": "SIG"}})
    out = foundry_client.tool_call_payload(tc)
    assert out["extra_content"]["google"]["thought_signature"] == "SIG"
    plain = foundry_client.tool_call_payload(SimpleNamespace(id="c2", function=SimpleNamespace(name="x", arguments="{}")))
    assert "extra_content" not in plain


def test_thought_signatures_and_stripping():
    history = [
        {"role": "user", "content": "hola"},
        {"role": "assistant", "content": None, "tool_calls": [
            {"id": "a", "type": "function", "function": {"name": "x", "arguments": "{}"}},
            {"id": "b", "type": "function", "function": {"name": "y", "arguments": "{}"}}]},
        {"role": "tool", "tool_call_id": "a", "content": "1"},
        {"role": "assistant", "content": None, "tool_calls": [
            {"id": "c", "type": "function", "function": {"name": "x", "arguments": "{}"},
             "extra_content": {"google": {"thought_signature": "REAL"}}}]},
    ]
    gem = foundry_client.with_thought_signatures(history)
    assert gem[1]["tool_calls"][0]["extra_content"]["google"]["thought_signature"] == foundry_client.GEMINI_DUMMY_SIGNATURE
    assert "extra_content" not in gem[1]["tool_calls"][1]
    assert gem[3]["tool_calls"][0]["extra_content"]["google"]["thought_signature"] == "REAL"
    assert "extra_content" not in history[1]["tool_calls"][0]  # no muta el original

    other = foundry_client.without_extra_content(history)
    assert all("extra_content" not in c for m in other for c in (m.get("tool_calls") or []))


# ─── reserva ───


class _Http429(Exception):
    status_code = 429


def test_fallback_on_rate_limit(monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "cloud")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "g")
    monkeypatch.setattr(settings, "QWEN_API_KEY", "q")
    monkeypatch.setattr(settings, "LLM_FALLBACK_REF", "qwen:qwen3.8-flash")
    routes = {None: _resolved("gemini", "gemini-3.1-flash-lite", {}),
              "qwen:qwen3.8-flash": _resolved("qwen", "qwen3.8-flash", {})}
    monkeypatch.setattr(foundry_client, "_route", lambda dep: routes[dep])
    used: list[str] = []

    def fake_complete(resolved, *a, **k):
        used.append(resolved.ref)
        if resolved.provider.slug == "gemini":
            raise _Http429("cuota")
        return "respuesta"

    monkeypatch.setattr(foundry_client, "_complete", fake_complete)
    assert foundry_client.chat_completion([{"role": "user", "content": "x"}]) == "respuesta"
    assert used == ["gemini:gemini-3.1-flash-lite", "qwen:qwen3.8-flash"]


def test_no_fallback_on_client_errors(monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "cloud")
    monkeypatch.setattr(settings, "QWEN_API_KEY", "q")
    monkeypatch.setattr(settings, "LLM_FALLBACK_REF", "qwen:qwen3.8-flash")
    monkeypatch.setattr(foundry_client, "_route", lambda dep: _resolved("gemini", "gemini-3.1-flash-lite", {}))

    class _Http400(Exception):
        status_code = 400

    def boom(*a, **k):
        raise _Http400("petición inválida")

    monkeypatch.setattr(foundry_client, "_complete", boom)
    with pytest.raises(_Http400):
        foundry_client.chat_completion([{"role": "user", "content": "x"}])


def test_fallback_needs_key(monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "cloud")
    monkeypatch.setattr(settings, "QWEN_API_KEY", "")
    monkeypatch.setattr(settings, "LLM_FALLBACK_REF", "qwen:qwen3.8-flash")
    monkeypatch.setattr(foundry_client, "_route", lambda dep: _resolved("gemini", "gemini-3.1-flash-lite", {}))
    monkeypatch.setattr(foundry_client, "_complete", lambda *a, **k: (_ for _ in ()).throw(_Http429("cuota")))
    with pytest.raises(_Http429):
        foundry_client.chat_completion([{"role": "user", "content": "x"}])
