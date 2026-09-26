"""Login Microsoft Entra ID (OAuth)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import get_password_hash, generate_oauth_state, store_oauth_state
from app.core.system_role_permissions import SYSTEM_ROLE_OPERADOR, ensure_system_roles_permissions
from app.core.permissions_catalog import ensure_permissions_catalog
from app.main import app
from app.models.role import Role
from app.models.user import User

client = TestClient(app)
DEMO_PASSWORD = "DemoValid1!"


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_permissions_catalog(db)
        ensure_system_roles_permissions(db)
        role = db.query(Role).filter(Role.name == SYSTEM_ROLE_OPERADOR).first()
        if role and not db.query(User).filter(User.email == "oauth.op@cognitionworkers.com").first():
            db.add(
                User(
                    email="oauth.op@cognitionworkers.com",
                    hashed_password=get_password_hash(DEMO_PASSWORD),
                    first_name="OAuth",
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


def _enable_oauth(monkeypatch, *, auto_provision: bool = True, allowed_domain: str = ""):
    monkeypatch.setattr(settings, "MICROSOFT_OAUTH_ENABLED", True)
    monkeypatch.setattr(settings, "MICROSOFT_CLIENT_ID", "test-client")
    monkeypatch.setattr(settings, "MICROSOFT_CLIENT_SECRET", "test-secret")
    monkeypatch.setattr(settings, "MICROSOFT_TENANT_ID", "test-tenant")
    monkeypatch.setattr(settings, "MICROSOFT_REDIRECT_URI", "http://test/oauth/callback")
    monkeypatch.setattr(settings, "FRONTEND_BASE_URL", "http://frontend.test")
    monkeypatch.setattr(settings, "MICROSOFT_AUTO_PROVISION", auto_provision)
    monkeypatch.setattr(settings, "MICROSOFT_ALLOWED_DOMAIN", allowed_domain)


def test_oauth_status_disabled_by_default():
    r = client.get("/api/auth/oauth/microsoft/status")
    assert r.status_code == 200
    assert r.json()["enabled"] is False


def test_oauth_url_unavailable_when_disabled():
    r = client.get("/api/auth/oauth/microsoft/url")
    assert r.status_code == 503


def test_oauth_url_when_enabled(monkeypatch):
    _enable_oauth(monkeypatch)
    r = client.get("/api/auth/oauth/microsoft/url")
    assert r.status_code == 200
    url = r.json()["authorization_url"]
    assert "login.microsoftonline.com/test-tenant/oauth2/v2.0/authorize" in url
    assert "client_id=test-client" in url


def test_oauth_callback_existing_user(monkeypatch):
    _enable_oauth(monkeypatch)

    async def fake_exchange(_code: str):
        return {
            "email": "oauth.op@cognitionworkers.com",
            "first_name": "OAuth",
            "last_name": "Operador",
            "microsoft_id": "ms-oid-1",
        }

    monkeypatch.setattr(
        "app.api.auth.exchange_code_for_microsoft_user",
        fake_exchange,
    )
    state = generate_oauth_state()
    store_oauth_state(state, "microsoft")
    r = client.get(
        "/api/auth/oauth/microsoft/callback",
        params={"code": "abc", "state": state},
        follow_redirects=False,
    )
    assert r.status_code == 302
    assert r.cookies.get("access_token")
    location = r.headers.get("location", "")
    assert location.startswith("http://frontend.test/app")
    assert "oauth_token=" in location


def test_oauth_callback_auto_provision(monkeypatch):
    _enable_oauth(monkeypatch, auto_provision=True)

    async def fake_exchange(_code: str):
        return {
            "email": "nuevo.oauth@cognitionworkers.com",
            "first_name": "Nueva",
            "last_name": "Cuenta",
            "microsoft_id": "ms-oid-new",
        }

    monkeypatch.setattr("app.api.auth.exchange_code_for_microsoft_user", fake_exchange)
    state = generate_oauth_state()
    store_oauth_state(state, "microsoft")
    r = client.get(
        "/oauth/callback",
        params={"code": "abc", "state": state},
        follow_redirects=False,
    )
    assert r.status_code == 302
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == "nuevo.oauth@cognitionworkers.com").first()
        assert user is not None
        assert user.auth_provider == "microsoft"
        assert user.oauth_provider_id == "ms-oid-new"
        role = db.query(Role).filter(Role.id == user.role_id).first()
        assert role and role.name == SYSTEM_ROLE_OPERADOR
    finally:
        db.close()


def test_oauth_callback_invalid_state(monkeypatch):
    _enable_oauth(monkeypatch)
    r = client.get(
        "/api/auth/oauth/microsoft/callback",
        params={"code": "abc", "state": "no-existe"},
        follow_redirects=False,
    )
    assert r.status_code == 302
    assert "oauth_error=invalid_state" in r.headers.get("location", "")


def test_oauth_callback_not_provisioned(monkeypatch):
    _enable_oauth(monkeypatch, auto_provision=False)

    async def fake_exchange(_code: str):
        return {"email": "desconocido@cognitionworkers.com", "microsoft_id": "x"}

    monkeypatch.setattr("app.api.auth.exchange_code_for_microsoft_user", fake_exchange)
    state = generate_oauth_state()
    store_oauth_state(state, "microsoft")
    r = client.get(
        "/api/auth/oauth/microsoft/callback",
        params={"code": "abc", "state": state},
        follow_redirects=False,
    )
    assert r.status_code == 302
    assert "oauth_error=user_not_provisioned" in r.headers.get("location", "")
