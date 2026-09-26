"""Dump TXT de configuración de agente (solo superadmin)."""
from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.permissions_catalog import ensure_permissions_catalog
from app.core.security import get_password_hash
from app.core.system_role_permissions import ensure_system_roles_permissions
from app.main import app
from app.models.knowledge_area import KnowledgeArea
from app.models.role import Role
from app.models.skill import Skill
from app.models.user import User
from app.services.agent_bundle_export import bundle_download_filename, render_agent_bundle_txt
from app.services.agent_catalog_service import create_agent
from app.services.knowledge_storage import get_knowledge_storage, reset_knowledge_storage

DEMO_PASSWORD = "DemoValid1!"
ADMIN_EMAIL = "test.admin.bundle@cognitionworkers.com"
SUPER_EMAIL = "test.super.bundle@cognitionworkers.com"


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_permissions_catalog(db)
        ensure_system_roles_permissions(db)
        admin_role = db.query(Role).filter(Role.name == "admin").first()
        if not db.query(User).filter(User.email == ADMIN_EMAIL).first():
            db.add(
                User(
                    email=ADMIN_EMAIL,
                    hashed_password=get_password_hash(DEMO_PASSWORD),
                    first_name="Admin",
                    last_name="Bundle",
                    role_id=admin_role.id if admin_role else None,
                    is_active=True,
                    is_verified=True,
                    is_superadmin=False,
                )
            )
        if not db.query(User).filter(User.email == SUPER_EMAIL).first():
            db.add(
                User(
                    email=SUPER_EMAIL,
                    hashed_password=get_password_hash(DEMO_PASSWORD),
                    first_name="Super",
                    last_name="Bundle",
                    role_id=admin_role.id if admin_role else None,
                    is_active=True,
                    is_verified=True,
                    is_superadmin=True,
                )
            )
        db.commit()
    finally:
        db.close()
    yield


@pytest.fixture
def db() -> Session:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture(autouse=True)
def memory_knowledge(monkeypatch):
    monkeypatch.setattr(settings, "KNOWLEDGE_BACKEND", "memory")
    reset_knowledge_storage()
    yield
    reset_knowledge_storage()


def _seed_agent(db: Session) -> tuple[str, str]:
    tag = uuid4().hex[:8]
    skill_slug = f"sk1_bundle_{tag}"
    area_slug = f"area_bundle_{tag}"
    if db.query(Skill).filter(Skill.slug == skill_slug).first() is None:
        db.add(
            Skill(
                slug=skill_slug,
                name="Skill bundle",
                version="v1",
                status="prototipo",
                summary="Resumen de skill de ensayo",
                description="Descripción larga de la skill.",
                flujo=["Leer plantilla", "Cruzar con stock"],
                reglas=["No inventar filas"],
                done_when={"product_exts": [".xlsx"]},
                required_tools=["excel_rango"],
            )
        )
    if db.query(KnowledgeArea).filter(KnowledgeArea.slug == area_slug).first() is None:
        db.add(
            KnowledgeArea(
                slug=area_slug,
                name="Área bundle",
                path_prefix=f"{area_slug}/",
            )
        )
    db.flush()
    agent = create_agent(
        db,
        {
            "name": f"Agente Bundle {tag}",
            "mission": "Misión de ensayo para dump.",
            "reglas": ["Regla A del agente"],
            "skill_slugs": [skill_slug],
            "knowledge_grants": [{"area_slug": area_slug, "access_level": "read"}],
        },
    )
    storage = get_knowledge_storage()
    storage.save(f"{area_slug}/README.md", b"# Indice\n\nCriterio de ensayo.\n")
    storage.save(f"{area_slug}/plantilla.xlsx", b"PK\x03\x04binario")
    return agent.slug, area_slug


def _login(client: TestClient, email: str):
    login = client.post("/api/auth/login", json={"email": email, "password": DEMO_PASSWORD})
    assert login.status_code == 200, login.text
    return login.cookies


def test_bundle_filename_uses_slug():
    assert bundle_download_filename("de-vays") == "agente-de-vays-configuracion.txt"


def test_render_bundle_includes_agent_skill_and_knowledge(db: Session):
    slug, area_slug = _seed_agent(db)
    from app.services.agent_catalog_service import get_agent

    agent = get_agent(db, slug)
    assert agent is not None
    text = render_agent_bundle_txt(db, agent)
    assert "CWP_AGENT_BUNDLE v1" in text
    assert f"agente: {slug}" in text
    assert "Misión de ensayo para dump." in text
    assert "Regla A del agente" in text
    assert "sk1_bundle_" in text
    assert "Skill bundle" in text
    assert "Leer plantilla" in text
    assert "excel_rango" in text
    assert "Criterio de ensayo." in text
    assert f"{area_slug}/README.md" in text
    assert f"{area_slug}/plantilla.xlsx" in text
    assert "PK" not in text
    assert "SECCIÓN: SKILLS" in text
    assert "SECCIÓN: KNOWLEDGE" in text
    assert "FIN CWP_AGENT_BUNDLE" in text


def test_export_requires_auth(client: TestClient):
    r = client.get("/api/platform/agents/nope/export")
    assert r.status_code == 401


def test_export_forbidden_for_platform_admin(client: TestClient, db: Session):
    slug, _ = _seed_agent(db)
    cookies = _login(client, ADMIN_EMAIL)
    r = client.get(f"/api/platform/agents/{slug}/export", cookies=cookies)
    assert r.status_code == 403


def test_export_ok_for_superadmin(client: TestClient, db: Session):
    slug, area_slug = _seed_agent(db)
    cookies = _login(client, SUPER_EMAIL)
    r = client.get(f"/api/platform/agents/{slug}/export", cookies=cookies)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("text/plain")
    assert "attachment" in r.headers.get("content-disposition", "")
    assert slug.encode() in r.content
    assert b"Criterio de ensayo." in r.content
    assert area_slug.encode() in r.content


def test_export_unknown_agent(client: TestClient):
    cookies = _login(client, SUPER_EMAIL)
    r = client.get("/api/platform/agents/no-existe-bundle/export", cookies=cookies)
    assert r.status_code == 404
