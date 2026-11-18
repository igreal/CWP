"""Tests del magic link: petición anti-enumeración y canje de un solo uso."""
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
EMAIL = "test.magic@example.com"


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_permissions_catalog(db)
        ensure_system_roles_permissions(db)
        role = db.query(Role).filter(Role.name == "operador").first()
        if role and not db.query(User).filter(User.email == EMAIL).first():
            db.add(
                User(
                    email=EMAIL,
                    hashed_password=get_password_hash(DEMO_PASSWORD),
                    first_name="Test",
                    last_name="Magic",
                    role_id=role.id,
                    is_active=True,
                    is_verified=True,
                )
            )
            db.commit()
    finally:
        db.close()
    yield


@pytest.fixture(autouse=True)
def _no_rate_limit(monkeypatch):
    async def _noop(*_args, **_kwargs):
        return None

    monkeypatch.setattr("app.api.auth.apply_rate_limit", _noop)


def _user_id() -> str:
    db = SessionLocal()
    try:
        return str(db.query(User).filter(User.email == EMAIL).first().id)
    finally:
        db.close()


def test_magic_link_request_generic_response(monkeypatch):
    """Email desconocido → misma respuesta, sin dev_link ni enlace generado."""
    monkeypatch.setattr("app.services.magic_link.create_token", lambda *_a, **_k: "tok")
    r = client.post("/api/auth/magic-link", json={"email": "nadie@example.com"})
    assert r.status_code == 200
    assert "message" in r.json()
    assert "dev_link" not in r.json()


def test_magic_link_request_known_user(monkeypatch):
    """Usuario válido en el tenant → token emitido; sin SMTP en dev llega dev_link."""
    monkeypatch.setattr("app.services.magic_link.create_token", lambda *_a, **_k: "tok123")
    monkeypatch.setattr("app.services.mailer.send_magic_link", lambda *_a, **_k: False)
    r = client.post("/api/auth/magic-link", json={"email": EMAIL})
    assert r.status_code == 200
    body = r.json()
    assert "message" in body
    assert body.get("dev_link", "").endswith("token=tok123")


def test_magic_link_verify_redirects_with_tokens(monkeypatch):
    """Token válido → 302 a la consola con tokens en el fragmento."""
    uid = _user_id()
    monkeypatch.setattr("app.services.magic_link.consume_token", lambda t: (uid, None) if t == "tok123" else None)
    monkeypatch.setattr("app.services.magic_link.user_in_tenant", lambda *_a: True)

    r = TestClient(app).get("/api/auth/magic-link/verify?token=tok123", follow_redirects=False)
    assert r.status_code == 302
    location = r.headers["location"]
    assert "/app" in location
    assert "oauth_token=" in location and "oauth_refresh=" in location


def test_magic_link_verify_invalid_or_reused(monkeypatch):
    """Token inexistente/ya usado → redirect a login con error."""
    monkeypatch.setattr("app.services.magic_link.consume_token", lambda _t: None)
    r = TestClient(app).get("/api/auth/magic-link/verify?token=malo", follow_redirects=False)
    assert r.status_code == 302
    assert "magic_expired" in r.headers["location"]


def test_magic_link_single_use(monkeypatch):
    """consume_token se borra al leer: el segundo canje falla."""
    uid = _user_id()
    store = {"t1": True}
    monkeypatch.setattr(
        "app.services.magic_link.consume_token",
        lambda t: (uid, None) if store.pop(t, None) else None,
    )
    monkeypatch.setattr("app.services.magic_link.user_in_tenant", lambda *_a: True)

    first = TestClient(app).get("/api/auth/magic-link/verify?token=t1", follow_redirects=False)
    assert first.status_code == 302 and "oauth_token=" in first.headers["location"]
    second = TestClient(app).get("/api/auth/magic-link/verify?token=t1", follow_redirects=False)
    assert "magic_expired" in second.headers["location"]
