"""Áreas anidadas de capacidades y política de borrado."""
from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.models.agent import Agent
from app.models.skill import Skill
from app.services import platform_catalog_service as catalog
from app.services import skill_area_service as areas


class _User:
    email = "test.skills@cognitionworkers.com"
    name = "Test Skills"


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture
def db() -> Session:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


def test_create_nested_area_and_tree(db: Session):
    suffix = uuid4().hex[:8]
    root = areas.create_area(
        db, {"slug": f"vays_{suffix}", "name": "VAyS", "description": "Exclusiones"}
    )
    child = areas.create_area(
        db,
        {
            "slug": "fase_1",
            "name": "Fase 1",
            "parent_path": root.path,
        },
    )
    assert child.path == f"{root.path}fase_1/"
    tree = areas.get_tree(db, root.path)
    folders = [e for e in tree["entries"] if e["kind"] == "folder"]
    assert any(e["path"] == child.path for e in folders)


def test_skill_lands_in_area_and_filter(db: Session):
    suffix = uuid4().hex[:8]
    root = areas.create_area(db, {"slug": f"consulta_{suffix}", "name": "Consulta"})
    skill = catalog.create_skill(
        db,
        {
            "slug": f"leer_estado_{suffix}",
            "name": "Leer estado",
            "area_path": root.path,
        },
        _User(),
    )
    assert skill.area_id == root.id
    listed = catalog.list_skills(db, area_path=root.path)
    assert [s.slug for s in listed] == [skill.slug]


def test_delete_published_skill_without_agents(db: Session):
    suffix = uuid4().hex[:8]
    skill = catalog.create_skill(
        db, {"slug": f"borrar_pub_{suffix}", "name": "Borrar publicada"}, _User()
    )
    catalog.publish_skill(db, skill.slug, _User())
    catalog.delete_skill(db, skill.slug, _User())
    with pytest.raises(HTTPException) as exc:
        catalog.get_skill(db, skill.slug)
    assert exc.value.status_code == 404


def test_delete_skill_blocked_when_agent_uses_it(db: Session):
    suffix = uuid4().hex[:8]
    skill = catalog.create_skill(
        db, {"slug": f"usada_{suffix}", "name": "Usada"}, _User()
    )
    agent = Agent(slug=f"agente_{suffix}", name="Agente test", enabled=True)
    agent.skills.append(skill)
    db.add(agent)
    db.commit()
    with pytest.raises(HTTPException) as exc:
        catalog.delete_skill(db, skill.slug, _User())
    assert exc.value.status_code == 409
    assert agent.slug in str(exc.value.detail)


def test_cannot_delete_area_with_skills(db: Session):
    suffix = uuid4().hex[:8]
    root = areas.create_area(db, {"slug": f"ocupada_{suffix}", "name": "Ocupada"})
    catalog.create_skill(
        db,
        {"slug": f"dentro_{suffix}", "name": "Dentro", "area_path": root.path},
        _User(),
    )
    with pytest.raises(HTTPException) as exc:
        areas.delete_area(db, root.id)
    assert exc.value.status_code == 409
