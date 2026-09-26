"""E2E contra la API en marcha (Alembic + contenedor).

Se omite si el backend no está escuchando (p. ej. CI de pytest sin uvicorn).
"""
from __future__ import annotations

import os

import httpx
import pytest

ADMIN_EMAIL = "kiril@aliseda.com"
ADMIN_PASSWORD = "K1r1lAl1s3da2026#"

_CANDIDATES = [
    os.environ.get("KIRIL_E2E_BASE_URL", "").rstrip("/"),
    "http://127.0.0.1:8000",
    "http://127.0.0.1:8003",
    "http://127.0.0.1:8008",
]


def _live_base() -> str | None:
    for url in _CANDIDATES:
        if not url:
            continue
        try:
            r = httpx.get(f"{url}/health", timeout=2.0)
            if r.status_code == 200 and r.json().get("service") == "kiril-api":
                return url
        except Exception:
            continue
    return None


@pytest.fixture(scope="module")
def live():
    base = _live_base()
    if not base:
        pytest.skip("API local no disponible (levanta `docker compose up` en kiril/)")
    with httpx.Client(base_url=base, timeout=30.0, follow_redirects=True) as client:
        yield client


def _login(client: httpx.Client) -> dict[str, str]:
    r = client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, r.text
    csrf = r.headers.get("X-CSRF-Token") or client.cookies.get("csrf_token")
    assert csrf
    return {"X-CSRF-Token": csrf}


pytestmark = pytest.mark.integration


def test_live_health_ready_sqlserver(live: httpx.Client):
    r = live.get("/health/ready")
    assert r.status_code == 200, r.text
    checks = r.json()["checks"]
    assert checks["database"] == "ok", checks


def test_live_sql_sensitive_reads(live: httpx.Client):
    headers = _login(live)

    reads = [
        "/api/access/me",
        "/api/auth/me",
        "/api/admin/users?q=kiril&is_active=true",
        "/api/admin/roles",
        "/api/admin/permissions",
        "/api/platform/dashboard/summary",
        "/api/platform/agents",
        "/api/platform/skills",
        "/api/platform/knowledge/areas",
        "/api/platform/mcp-servers",
        "/api/platform/mcp-servers/runtime",
        "/api/platform/runtime",
        "/api/inbox/summary",
        "/api/inbox/agents",
        "/api/audit/events?limit=10",
    ]
    for path in reads:
        r = live.get(path, headers=headers)
        assert r.status_code == 200, f"{path}: {r.status_code} {r.text[:400]}"
