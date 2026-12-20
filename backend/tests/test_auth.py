"""Tests básicos de auth y permisos CWP."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import SessionLocal, Base, engine
from app.core.system_role_permissions import ensure_system_roles_permissions
from app.core.permissions_catalog import ensure_permissions_catalog
from app.core.security import get_password_hash
from app.models.user import User
from app.models.role import Role

client = TestClient(app)

DEMO_PASSWORD = "DemoValid1!"


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_permissions_catalog(db)
        ensure_system_roles_permissions(db)
        role = db.query(Role).filter(Role.name == "operador").first()
        if role and not db.query(User).filter(User.email == "test.op@example.com").first():
            db.add(
                User(
                    email="test.op@example.com",
                    hashed_password=get_password_hash(DEMO_PASSWORD),
                    first_name="Test",
                    last_name="Operador",
                    role_id=role.id,
                    is_active=True,
                    is_verified=True,
                )
            )
            db.commit()
    finally:
        db.close()
    yield


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["service"] == "cwp-api"


def test_microsoft_oauth_status_public():
    r = client.get("/api/auth/oauth/microsoft/status")
    assert r.status_code == 200
    assert "enabled" in r.json()


def test_login_and_access():
    r = client.post("/api/auth/login", json={"email": "test.op@example.com", "password": DEMO_PASSWORD})
    assert r.status_code == 200
    assert r.json().get("user", {}).get("email") == "test.op@example.com"
    cookies = r.cookies
    r2 = client.get("/api/access/me", cookies=cookies)
    assert r2.status_code == 200
    data = r2.json()
    assert "inbox" in data["tabs_permitidas"]
    assert "usuarios" not in data["tabs_permitidas"]


def test_refresh_returns_rotated_tokens_in_headers(monkeypatch):
    """El front cross-origin no ve cookies de be-cwp; el refresh nuevo va en header."""
    tokens: dict[str, str] = {}

    def store_token(token: str, user_id: str) -> None:
        tokens[token] = str(user_id)

    monkeypatch.setattr("app.api.auth.store_refresh_token", store_token)
    monkeypatch.setattr("app.api.auth.get_refresh_token_user", tokens.get)
    monkeypatch.setattr("app.api.auth.delete_refresh_token", lambda token: tokens.pop(token, None))
    monkeypatch.setattr("app.api.auth.store_csrf_token", lambda *_args, **_kwargs: None)

    login = client.post("/api/auth/login", json={"email": "test.op@example.com", "password": DEMO_PASSWORD})
    assert login.status_code == 200
    refresh = login.headers.get("X-Refresh-Token")
    assert refresh

    # Sin cookies: el fallback OAuth/sessionStorage (body) tiene que bastar.
    anonymous = TestClient(app)
    rotated = anonymous.post("/api/auth/refresh", json={"refresh_token": refresh})
    assert rotated.status_code == 200
    new_access = rotated.headers.get("X-Access-Token")
    new_refresh = rotated.headers.get("X-Refresh-Token")
    assert new_access
    assert new_refresh
    assert new_refresh != refresh

    stale = TestClient(app).post("/api/auth/refresh", json={"refresh_token": refresh})
    assert stale.status_code == 401

    again = TestClient(app).post("/api/auth/refresh", json={"refresh_token": new_refresh})
    assert again.status_code == 200
    assert again.headers.get("X-Refresh-Token")


def test_build_user_out_superadmin_sin_empresa():
    """Superadmin desde el dominio de plataforma (sin empresa): el login no debe dar 500."""
    from datetime import datetime, timezone

    from app.core.tenancy import reset_current_tenant, set_current_tenant
    from app.utils.user_helpers import build_user_out

    db = SessionLocal()
    tok = set_current_tenant(None)
    try:
        user = User(email="root@example.com", first_name="Root", is_superadmin=True,
                    is_active=True, is_verified=True, password_reset_required=False,
                    created_at=datetime.now(timezone.utc))
        out = build_user_out(user, db)
        assert out.is_superadmin and out.is_platform_operator
        assert out.role_id == "" and out.role_name is None and out.permissions == []
    finally:
        reset_current_tenant(tok)
        db.close()
