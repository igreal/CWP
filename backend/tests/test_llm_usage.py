"""Uso LLM, tarifas versionadas, hook de persistencia y métricas del dashboard."""
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401 — registra metadatos
from app.core.database import Base
from app.core.security import get_password_hash
from app.models.agent import Agent
from app.models.agent_run import AgentRun
from app.models.llm_usage import LlmUsageEvent
from app.models.user import User
from app.services.agent_run_engine import _escalate, _fail
from app.services.dashboard_metrics_service import build_dashboard_summary
from app.services.llm import llm_usage_service as usage_mod
from app.services.llm.llm_usage_service import (
    LLM_SURFACE_CHAT,
    LLM_SURFACE_CYCLE,
    LlmUsageContext,
    compute_cost,
    create_price_version,
    ensure_default_llm_prices,
    extract_usage,
    record_llm_usage,
)


@pytest.fixture
def db() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def _tag() -> str:
    return uuid4().hex[:8]


def _agent(db: Session, tag: str) -> Agent:
    agent = Agent(slug=f"uso_{tag}", name=f"Agente uso {tag}", enabled=True)
    db.add(agent)
    db.flush()
    return agent


def _user(db: Session, tag: str) -> User:
    user = User(
        email=f"uso.{tag}@example.com",
        hashed_password=get_password_hash("DemoValid1!"),
        first_name="Uso",
        last_name="Test",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    return user


def _run(db: Session, agent: Agent, user: User | None = None) -> AgentRun:
    run = AgentRun(
        agent_id=agent.id,
        correlation_id=f"corr-{uuid4().hex[:10]}",
        created_by=user.id if user is not None else None,
    )
    db.add(run)
    db.flush()
    return run


def _response(**kwargs):
    usage = SimpleNamespace(
        prompt_tokens=kwargs.get("prompt_tokens", 1000),
        completion_tokens=kwargs.get("completion_tokens", 250),
        total_tokens=kwargs.get("total_tokens", 1250),
        prompt_tokens_details=SimpleNamespace(cached_tokens=kwargs.get("cached_tokens")),
        completion_tokens_details=SimpleNamespace(reasoning_tokens=kwargs.get("reasoning_tokens")),
    )
    choice = SimpleNamespace(
        finish_reason=kwargs.get("finish_reason", "stop"),
        message=SimpleNamespace(content="ok"),
    )
    return SimpleNamespace(
        id=kwargs.get("id", "chatcmpl-test"),
        model=kwargs.get("model", "gpt-4.1-mini"),
        usage=usage,
        choices=[choice],
    )


def test_extract_usage_reads_cached_and_reasoning():
    usage = extract_usage(_response(cached_tokens=120, reasoning_tokens=40))
    assert usage["prompt_tokens"] == 1000
    assert usage["completion_tokens"] == 250
    assert usage["total_tokens"] == 1250
    assert usage["cached_tokens"] == 120
    assert usage["reasoning_tokens"] == 40


def test_compute_cost_bills_cached_apart():
    price = SimpleNamespace(
        input_per_1m=Decimal("0.400000"),
        output_per_1m=Decimal("1.600000"),
        cached_per_1m=Decimal("0.100000"),
    )
    cost = compute_cost(
        {"prompt_tokens": 1000, "completion_tokens": 500, "cached_tokens": 200},
        price,
    )
    assert cost == Decimal("0.00114000")


def test_record_llm_usage_persists_cost_and_model(db, monkeypatch):
    monkeypatch.setattr(usage_mod.settings, "AZURE_OPENAI_DEPLOYMENT", "gpt-4.1-mini")
    ensure_default_llm_prices(db)
    agent = _agent(db, _tag())
    user = _user(db, _tag())
    run = _run(db, agent, user)

    event = record_llm_usage(
        db,
        _response(id="chatcmpl-abc"),
        surface=LLM_SURFACE_CYCLE,
        latency_ms=42,
        agent_id=agent.id,
        user_id=user.id,
        run_id=run.id,
    )
    db.flush()
    stored = db.query(LlmUsageEvent).filter(LlmUsageEvent.id == event.id).one()
    assert stored.surface == "cycle"
    assert stored.prompt_tokens == 1000
    assert stored.request_id == "chatcmpl-abc"
    assert stored.price_version_id is not None
    assert stored.estimated_cost is not None
    assert float(stored.estimated_cost) > 0
    assert stored.currency == "USD"
    assert stored.dry_run is False


def test_price_version_supersedes_previous(db):
    tag = f"modelo-{_tag()}"
    first = create_price_version(
        db,
        deployment=tag,
        input_per_1m=Decimal("1"),
        output_per_1m=Decimal("2"),
        cached_per_1m=None,
    )
    db.flush()
    second = create_price_version(
        db,
        deployment=tag,
        input_per_1m=Decimal("3"),
        output_per_1m=Decimal("4"),
        cached_per_1m=Decimal("0.5"),
    )
    db.flush()
    db.refresh(first)
    assert first.effective_to is not None
    current = usage_mod.resolve_price(db, tag)
    assert current is not None
    assert str(current.id) == str(second.id)


def test_hook_records_after_completion(db, monkeypatch):
    from app.services.agent_chat_engine import _chat_completion_with_retry

    monkeypatch.setattr(usage_mod.settings, "AZURE_OPENAI_DEPLOYMENT", "gpt-4.1-mini")
    ensure_default_llm_prices(db)
    agent = _agent(db, _tag())
    fake = _response()
    monkeypatch.setattr("app.services.agent_chat_engine.chat_completion", lambda *a, **k: fake)

    before = db.query(LlmUsageEvent).count()
    _chat_completion_with_retry(
        [{"role": "user", "content": "hola"}],
        usage_ctx=LlmUsageContext(
            db=db,
            surface=LLM_SURFACE_CHAT,
            agent_id=str(agent.id),
        ),
    )
    db.flush()
    assert db.query(LlmUsageEvent).count() == before + 1
    last = db.query(LlmUsageEvent).order_by(LlmUsageEvent.created_at.desc()).first()
    assert last is not None
    assert last.surface == "chat"
    assert str(last.agent_id) == str(agent.id)


def test_hook_records_context_deployment(db, monkeypatch):
    from app.services.agent_chat_engine import _chat_completion_with_retry

    monkeypatch.setattr(usage_mod.settings, "AZURE_OPENAI_DEPLOYMENT", "gpt-4.1-mini")
    ensure_default_llm_prices(db)
    agent = _agent(db, _tag())
    fake = _response()
    monkeypatch.setattr("app.services.agent_chat_engine.chat_completion", lambda *a, **k: fake)

    _chat_completion_with_retry(
        [{"role": "user", "content": "hola"}],
        usage_ctx=LlmUsageContext(
            db=db,
            surface=LLM_SURFACE_CHAT,
            agent_id=str(agent.id),
            deployment="gpt-4.1",
        ),
    )
    db.flush()
    last = db.query(LlmUsageEvent).order_by(LlmUsageEvent.created_at.desc()).first()
    assert last is not None
    assert last.deployment == "gpt-4.1"


def test_fail_and_escalate_set_finished_at(db):
    agent = _agent(db, _tag())
    failed = _run(db, agent)
    escalated = _run(db, agent)
    _fail(db, failed, agent, "boom")
    _escalate(db, escalated, agent, "sin control")
    assert failed.finished_at is not None
    assert escalated.finished_at is not None
    assert failed.status == "failed"
    assert escalated.status == "escalated"


def test_dashboard_empty_payload_includes_usage_currency(db):
    summary = build_dashboard_summary(db, days=7)
    assert summary["usage"]["currency"] == "USD"
    assert summary["usage"]["llm_calls"] == 0
    assert summary["ops"]["cycles_open"] == 0
    assert summary["by_agent"] == []
    assert summary["by_model"] == []
    assert summary["daily"] == []


def test_dashboard_schema_fills_missing_usage():
    from app.schemas.platform import DashboardSummaryOut

    out = DashboardSummaryOut(
        agents_total=2,
        agents_enabled=1,
        mcp_servers=0,
        mcp_tools=0,
        skills=0,
        knowledge_areas=0,
    )
    assert out.usage.currency == "USD"
    assert out.ops.chat_sessions == 0


def test_dashboard_excludes_dry_run_by_default(db, monkeypatch):
    monkeypatch.setattr(usage_mod.settings, "AZURE_OPENAI_DEPLOYMENT", "gpt-4.1-mini")
    ensure_default_llm_prices(db)
    agent = _agent(db, _tag())
    record_llm_usage(
        db,
        _response(prompt_tokens=2000, completion_tokens=100, total_tokens=2100),
        surface=LLM_SURFACE_CYCLE,
        latency_ms=10,
        agent_id=agent.id,
    )
    record_llm_usage(
        db,
        _response(prompt_tokens=9000, completion_tokens=900, total_tokens=9900),
        surface=LLM_SURFACE_CYCLE,
        latency_ms=10,
        agent_id=agent.id,
        dry_run=True,
    )
    db.flush()

    summary = build_dashboard_summary(db, days=7)
    assert summary["usage"]["llm_calls"] >= 1
    agent_row = next(row for row in summary["by_agent"] if row["agent_id"] == str(agent.id))
    assert agent_row["prompt_tokens"] == 2000
    assert agent_row["estimated_cost"] > 0
    assert any(row["deployment"] == "gpt-4.1-mini" for row in summary["by_model"])

    with_dry = build_dashboard_summary(db, days=7, include_dry_run=True)
    dry_row = next(row for row in with_dry["by_agent"] if row["agent_id"] == str(agent.id))
    assert dry_row["prompt_tokens"] == 11000


def test_seed_prices_gpt54_mini_with_real_rate(db, monkeypatch):
    monkeypatch.setattr(usage_mod.settings, "AZURE_OPENAI_DEPLOYMENT", "gpt-5.4-mini")
    ensure_default_llm_prices(db)
    event = record_llm_usage(
        db,
        _response(prompt_tokens=1_000_000, completion_tokens=1_000_000, total_tokens=2_000_000, cached_tokens=0),
        surface=LLM_SURFACE_CYCLE,
        latency_ms=5,
    )
    db.flush()
    # 0,75 entrada + 4,50 salida por millón.
    assert event.estimated_cost == Decimal("5.25000000")
    assert event.currency == "USD"


def test_unknown_deployment_is_not_priced_with_borrowed_rate(db, monkeypatch):
    """Azure: un deployment sin tarifa conocida no recibe una tarifa prestada."""
    monkeypatch.setattr(usage_mod.settings, "LLM_PROVIDER", "azure")
    monkeypatch.setattr(usage_mod.settings, "AZURE_OPENAI_DEPLOYMENT", "modelo-sin-tarifa")
    ensure_default_llm_prices(db)
    assert usage_mod.resolve_price(db, "modelo-sin-tarifa") is None
    event = record_llm_usage(db, _response(), surface=LLM_SURFACE_CHAT, latency_ms=5)
    db.flush()
    assert event.estimated_cost is None

    summary = build_dashboard_summary(db, days=7)
    assert summary["usage"]["unpriced_calls"] == 1
    assert summary["usage"]["unpriced_deployments"] == ["modelo-sin-tarifa"]


def test_local_model_gets_zero_price(db, monkeypatch):
    """Proveedor local (Ollama): el modelo por defecto se registra a coste 0."""
    from uuid import uuid4

    model = f"local-{uuid4().hex[:6]}:7b"
    monkeypatch.setattr(usage_mod.settings, "LLM_PROVIDER", "ollama")
    monkeypatch.setattr(usage_mod.settings, "AZURE_OPENAI_DEPLOYMENT", model)
    ensure_default_llm_prices(db)
    price = usage_mod.resolve_price(db, model)
    assert price is not None
    assert price.input_per_1m == Decimal("0") and price.output_per_1m == Decimal("0")


def test_recalculate_applies_new_rate_to_history(db, monkeypatch):
    from datetime import datetime

    from app.services.llm.llm_usage_service import recalculate_usage_costs

    monkeypatch.setattr(usage_mod.settings, "AZURE_OPENAI_DEPLOYMENT", "modelo-tarde")
    event = record_llm_usage(
        db,
        _response(prompt_tokens=1_000_000, completion_tokens=0, total_tokens=1_000_000),
        surface=LLM_SURFACE_CYCLE,
        latency_ms=5,
        at=datetime(2026, 9, 1),
    )
    db.flush()
    assert event.estimated_cost is None

    create_price_version(
        db,
        deployment="modelo-tarde",
        input_per_1m=Decimal("2"),
        output_per_1m=Decimal("8"),
        cached_per_1m=None,
        effective_from=datetime(2026, 1, 1),
    )
    db.flush()
    assert recalculate_usage_costs(db, deployment="modelo-tarde") == 1
    assert event.estimated_cost == Decimal("2.00000000")


def test_dashboard_month_period_starts_on_first_day(db, monkeypatch):
    from datetime import datetime

    monkeypatch.setattr(usage_mod.settings, "AZURE_OPENAI_DEPLOYMENT", "gpt-5.4-mini")
    ensure_default_llm_prices(db)
    for when in (datetime(2026, 8, 31, 23, 0), datetime(2026, 9, 1, 0, 30), datetime(2026, 9, 15, 12, 0)):
        record_llm_usage(db, _response(), surface=LLM_SURFACE_CYCLE, latency_ms=5, at=when)
    db.flush()

    now = datetime(2026, 9, 16, 10, 0)
    summary = build_dashboard_summary(db, period="month", now=now)
    assert summary["period"] == "month"
    assert summary["period_start"] == "2026-09-01"
    assert summary["period_days"] == 16
    assert summary["usage"]["llm_calls"] == 2

    rolling = build_dashboard_summary(db, days=30, now=now)
    assert rolling["period"] == "rolling"
    assert rolling["usage"]["llm_calls"] == 3
