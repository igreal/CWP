"""Ajustes globales de motor: overlay de Ajustes sobre .env."""
from types import SimpleNamespace

import pytest
from sqlalchemy.orm import Session

import app.models  # noqa: F401

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.models.platform_runtime import PLATFORM_RUNTIME_ROW_ID, PlatformRuntimeSettings
from app.services.llm.agent_limits import run_max_rounds_per_advance
from app.services.platform_runtime_settings import (
    PlatformRuntimeError,
    apply_overrides,
    effective_map,
    get_int,
    invalidate_overrides_cache,
    load_overrides,
)


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture
def db() -> Session:
    session = SessionLocal()
    prev = load_overrides(session)
    try:
        yield session
        session.rollback()
    finally:
        session.close()
        restore = SessionLocal()
        try:
            row = (
                restore.query(PlatformRuntimeSettings)
                .filter(PlatformRuntimeSettings.id == PLATFORM_RUNTIME_ROW_ID)
                .first()
            )
            if prev:
                if row is None:
                    restore.add(PlatformRuntimeSettings(id=PLATFORM_RUNTIME_ROW_ID, values=prev))
                else:
                    row.values = prev
            elif row is not None:
                restore.delete(row)
            restore.commit()
        finally:
            restore.close()
            invalidate_overrides_cache()


def test_env_defaults_when_no_overlay(db, monkeypatch):
    monkeypatch.setattr(
        "app.services.platform_runtime_settings._cached_overrides",
        lambda session=None: {},
    )
    invalidate_overrides_cache()
    assert get_int("runs_max_rounds_per_advance") == settings.RUNS_MAX_ROUNDS_PER_ADVANCE


def test_ajustes_overlay_wins_for_all_agents(db):
    apply_overrides(db, {"runs_max_rounds_per_advance": 24})
    db.commit()
    invalidate_overrides_cache()
    assert get_int("runs_max_rounds_per_advance", db) == 24
    agent = SimpleNamespace(checkpoint_config=None)
    assert run_max_rounds_per_advance(agent) == 24


def test_reject_rounds_above_ceiling(db):
    with pytest.raises(PlatformRuntimeError, match="entre"):
        apply_overrides(db, {"runs_max_rounds_per_advance": 500})


def test_can_raise_ceiling_and_rounds_together(db):
    apply_overrides(
        db,
        {
            "runs_max_rounds_per_advance_max": 80,
            "runs_max_rounds_per_advance": 60,
        },
    )
    db.commit()
    invalidate_overrides_cache()
    knobs = effective_map(db)
    assert knobs["runs_max_rounds_per_advance_max"] == 80
    assert knobs["runs_max_rounds_per_advance"] == 60
