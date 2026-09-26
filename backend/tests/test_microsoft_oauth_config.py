"""Configuración OAuth sin base de datos."""
from fastapi import HTTPException

from app.core.config import Settings
from app.core.startup_checks import production_config_errors
from app.services.microsoft_oauth import _extract_email, _validate_allowed_domain


def test_microsoft_oauth_configured_requires_secret_and_redirect():
    s = Settings(
        MICROSOFT_OAUTH_ENABLED=True,
        MICROSOFT_CLIENT_ID="id",
        MICROSOFT_CLIENT_SECRET="secret",
        MICROSOFT_TENANT_ID="tenant",
        MICROSOFT_REDIRECT_URI="https://be-cwp.cognitionworkers.com/oauth/callback",
    )
    assert s.microsoft_oauth_configured is True
    assert s.microsoft_redirect_uri == "https://be-cwp.cognitionworkers.com/oauth/callback"


def test_microsoft_redirect_uri_from_public_backend():
    s = Settings(
        MICROSOFT_REDIRECT_URI="",
        PUBLIC_BACKEND_BASE_URL="https://be-cwp.cognitionworkers.com",
    )
    assert s.microsoft_redirect_uri == "https://be-cwp.cognitionworkers.com/oauth/callback"


def test_microsoft_oauth_not_configured_without_secret():
    s = Settings(
        MICROSOFT_OAUTH_ENABLED=True,
        MICROSOFT_CLIENT_SECRET="",
        PUBLIC_BACKEND_BASE_URL="https://be-cwp.cognitionworkers.com",
    )
    assert s.microsoft_oauth_configured is False


def test_frontend_base_url_falls_back_to_origins():
    s = Settings(
        FRONTEND_BASE_URL="",
        ALLOWED_ORIGINS="https://cwp.cognitionworkers.com,http://localhost:5179",
    )
    assert s.frontend_base_url == "https://cwp.cognitionworkers.com"


def test_production_errors_when_oauth_enabled_without_secret(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "MICROSOFT_OAUTH_ENABLED", True)
    monkeypatch.setattr(settings, "MICROSOFT_CLIENT_SECRET", "")
    monkeypatch.setattr(settings, "MICROSOFT_REDIRECT_URI", "")
    monkeypatch.setattr(settings, "PUBLIC_BACKEND_BASE_URL", "")
    errors = "\n".join(production_config_errors())
    assert "MICROSOFT_CLIENT_SECRET" in errors


def test_extract_email_prefers_mail():
    assert _extract_email({"mail": "A@CognitionWorkers.com", "userPrincipalName": "x@x"}) == "a@cognitionworkers.com"


def test_validate_allowed_domain_csv(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "MICROSOFT_ALLOWED_DOMAIN", "cognitionworkers.com, cognitionworkers.com")
    _validate_allowed_domain({"mail": "user@cognitionworkers.com"})
    try:
        _validate_allowed_domain({"mail": "user@otro.com"})
        raise AssertionError("debía rechazar el dominio")
    except HTTPException as exc:
        assert exc.status_code == 403
