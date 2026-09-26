"""Import de skills desde fichero: upsert por slug y publicación opcional."""
from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.core.database import Base, SessionLocal, engine
from app.models.skill import Skill
from app.services import platform_catalog_service as catalog

USER = SimpleNamespace(email="import.test@cognitionworkers.com")


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def test_import_creates_and_publishes(db):
    slug = f"imp-skill-{uuid.uuid4().hex[:8]}"
    results = catalog.import_skills(
        db,
        [
            {
                "slug": slug,
                "name": "Skill importada",
                "summary": "resumen",
                "flujo": ["paso 1", "paso 2"],
                "reglas": ["regla 1"],
                "done_when": {"product_ext": [".xlsx"]},
            }
        ],
        USER,
        publish=True,
    )
    assert len(results) == 1
    assert results[0]["slug"] == slug
    assert results[0]["action"] == "created"
    assert results[0]["status"] == "publicado"

    skill = db.query(Skill).filter(Skill.slug == slug).first()
    assert skill is not None
    assert skill.flujo == ["paso 1", "paso 2"]
    assert skill.done_when == {"product_ext": [".xlsx"]}


def test_import_updates_only_present_fields(db):
    slug = f"imp-skill-{uuid.uuid4().hex[:8]}"
    catalog.import_skills(
        db,
        [{"slug": slug, "name": "Original", "summary": "v1", "flujo": ["paso 1"]}],
        USER,
    )
    results = catalog.import_skills(db, [{"slug": slug, "summary": "v2"}], USER)
    assert results[0]["action"] == "updated"

    skill = db.query(Skill).filter(Skill.slug == slug).first()
    db.refresh(skill)
    assert skill.summary == "v2"
    # Los campos ausentes del fichero no se tocan.
    assert skill.name == "Original"
    assert skill.flujo == ["paso 1"]


def test_import_create_without_name_fails_naming_slug(db):
    slug = f"imp-skill-{uuid.uuid4().hex[:8]}"
    with pytest.raises(HTTPException) as exc:
        catalog.import_skills(db, [{"slug": slug}], USER)
    assert slug in str(exc.value.detail)
    assert db.query(Skill).filter(Skill.slug == slug).first() is None


def test_import_invalid_slug_rejected(db):
    with pytest.raises(HTTPException):
        catalog.import_skills(db, [{"slug": "xx", "name": "Demasiado corto"}], USER)
