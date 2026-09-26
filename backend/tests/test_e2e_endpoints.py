"""E2E de todos los endpoints HTTP contra SQL Server.

Cubre CRUD real (GUID, booleanos, JSON, ILIKE) para detectar regresiones
del cambio PostgreSQL → SQL Server. Los conectores LLM/MCP externos se
ejercitan pero no se exige que el servicio remoto esté vivo.
"""
from __future__ import annotations

import re
import uuid
from typing import Any

import pytest

from fastapi.testclient import TestClient

import app.models  # noqa: F401
from app.core.database import Base, SessionLocal, engine
from app.core.permissions_catalog import ensure_permissions_catalog
from app.core.security import get_password_hash
from app.core.system_role_mcp_grants import ensure_system_role_mcp_grants
from app.core.system_role_permissions import (
    SYSTEM_ROLE_OPERADOR,
    SYSTEM_ROLE_SUPER_ADMIN,
    ensure_system_roles_permissions,
)
from app.main import app
from app.models.role import Role
from app.models.user import User

ADMIN_EMAIL = "admin@cognitionworkers.com"
ADMIN_PASSWORD = "CwpAdmin2026#"
USER_PASSWORD = "E2eSqlSrv1!"
NEW_PASSWORD = "E2eSqlSrv2!"


def _uid() -> str:
    return uuid.uuid4().hex[:10]


def _path_only(url: str) -> str:
    return url.split("?")[0]


def _template_re(path: str) -> re.Pattern[str]:
    return re.compile("^" + re.sub(r"\{[^}]+\}", r"[^/]+", path) + "$")


def _covered(hits: set[tuple[str, str]], method: str, template: str) -> bool:
    rx = _template_re(template)
    return any(m == method.upper() and rx.match(path) for m, path in hits)


class Tracker:
    def __init__(self, client: TestClient):
        self.client = client
        self.hits: set[tuple[str, str]] = set()
        self.headers: dict[str, str] = {}

    def _call(self, method: str, path: str, **kwargs: Any):
        headers = dict(self.headers)
        headers.update(kwargs.pop("headers", None) or {})
        response = getattr(self.client, method)(path, headers=headers, **kwargs)
        self.hits.add((method.upper(), _path_only(path)))
        return response

    def get(self, path: str, **kwargs: Any):
        return self._call("get", path, **kwargs)

    def post(self, path: str, **kwargs: Any):
        return self._call("post", path, **kwargs)

    def patch(self, path: str, **kwargs: Any):
        return self._call("patch", path, **kwargs)

    def put(self, path: str, **kwargs: Any):
        return self._call("put", path, **kwargs)

    def delete(self, path: str, **kwargs: Any):
        return self._call("delete", path, **kwargs)

    def login(self, email: str, password: str):
        response = self.post("/api/auth/login", json={"email": email, "password": password})
        assert response.status_code == 200, response.text
        csrf = response.headers.get("X-CSRF-Token") or self.client.cookies.get("csrf_token")
        assert csrf, "login no devolvió CSRF"
        self.headers["X-CSRF-Token"] = csrf
        return response

    def logout(self):
        response = self.post("/api/auth/logout")
        self.headers.pop("X-CSRF-Token", None)
        self.client.cookies.clear()
        return response


def assert_status(response, expected: int | set[int], context: str) -> None:
    allowed = {expected} if isinstance(expected, int) else expected
    if response.status_code not in allowed:
        pytest.fail(f"{context}: HTTP {response.status_code} — {response.text[:800]}")


def assert_not_sql_crash(response, context: str) -> None:
    if response.status_code < 500:
        return
    body = (response.text or "").lower()
    markers = ("pyodbc", "odbc driver", "sql server", "mssql", "programmingerror", "jsonb", "uuid")
    if any(m in body for m in markers):
        pytest.fail(f"{context}: error SQL Server ({response.status_code}) — {response.text[:800]}")


@pytest.fixture(scope="module")
def api():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_permissions_catalog(db)
        ensure_system_roles_permissions(db)
        ensure_system_role_mcp_grants(db)
        role = db.query(Role).filter(Role.name == SYSTEM_ROLE_SUPER_ADMIN).first()
        assert role is not None
        user = db.query(User).filter(User.email == ADMIN_EMAIL).first()
        if user is None:
            db.add(
                User(
                    email=ADMIN_EMAIL,
                    hashed_password=get_password_hash(ADMIN_PASSWORD),
                    first_name="CWP",
                    last_name="Sur",
                    role_id=role.id,
                    is_superadmin=True,
                    is_active=True,
                    is_verified=True,
                )
            )
        else:
            user.hashed_password = get_password_hash(ADMIN_PASSWORD)
            user.role_id = role.id
            user.is_superadmin = True
            user.is_active = True
            user.is_verified = True
            user.password_reset_required = False
        db.commit()
    finally:
        db.close()

    yield Tracker(TestClient(app))


# Recorrido E2E heredado: aún llama a POST /api/platform/knowledge, sustituido por
# /api/knowledge (áreas + almacén). Pendiente de reescribir contra la API actual.
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skip(reason="E2E heredado desactualizado respecto a la API de conocimiento"),
]


def test_health_and_ready(api: Tracker):
    r = api.get("/health")
    assert_status(r, 200, "GET /health")
    assert r.json()["service"] == "cwp-api"

    r = api.get("/health/ready")
    assert_status(r, 200, "GET /health/ready")
    body = r.json()
    assert body["checks"]["database"] == "ok", body


def test_unauthenticated_platform_is_401():
    r = TestClient(app).get("/api/platform/agents")
    assert r.status_code == 401


def test_all_endpoints_against_sql_server(api: Tracker):
    tag = _uid()
    api.login(ADMIN_EMAIL, ADMIN_PASSWORD)

    # --- Auth lectura / refresh / perfil ---
    r = api.get("/api/auth/me")
    assert_status(r, 200, "GET /api/auth/me")
    me = r.json()
    admin_id = me["id"]

    r = api.get("/api/auth/me/access")
    assert_status(r, 200, "GET /api/auth/me/access")

    r = api.get("/api/access/me")
    assert_status(r, 200, "GET /api/access/me")
    assert "inbox" in r.json().get("tabs_permitidas", [])

    r = api.post("/api/auth/refresh")
    assert_status(r, 200, "POST /api/auth/refresh")
    csrf = r.headers.get("X-CSRF-Token") or api.client.cookies.get("csrf_token")
    if csrf:
        api.headers["X-CSRF-Token"] = csrf

    r = api.put("/api/auth/me", json={"first_name": "CWP", "last_name": "E2E"})
    assert_status(r, 200, "PUT /api/auth/me")

    r = api.post("/api/auth/reset-password", json={"new_password": USER_PASSWORD})
    assert_status(r, 400, "POST /api/auth/reset-password sin flag")

    r = api.get("/api/auth/oauth/microsoft/status")
    assert_status(r, 200, "GET /api/auth/oauth/microsoft/status")

    r = api.get("/api/auth/oauth/microsoft/url")
    assert_status(r, 503, "GET /api/auth/oauth/microsoft/url sin configurar")

    r = api.get("/api/auth/oauth/microsoft/callback")
    assert_status(r, 503, "GET /api/auth/oauth/microsoft/callback sin configurar")

    r = api.get("/api/auth/needs-first-admin")
    assert_status(r, 200, "GET /api/auth/needs-first-admin")
    assert r.json()["needs"] is False

    r = api.get("/api/auth/setup-token")
    assert_status(r, 403, "GET /api/auth/setup-token con admin existente")

    r = api.post(
        "/api/auth/create-first-admin",
        json={
            "email": f"first.{tag}@example.com",
            "password": USER_PASSWORD,
            "first_name": "No",
            "last_name": "Admin",
        },
        headers={"X-Setup-Token": "token-invalido"},
    )
    assert_status(r, {400, 401, 403}, "POST /api/auth/create-first-admin")

    r = api.post("/api/auth/recuperar-password", json={"email": ADMIN_EMAIL})
    assert_status(r, {200, 429}, "POST /api/auth/recuperar-password")

    r = api.post(
        "/api/auth/restablecer-password",
        json={"token": "token-invalido", "new_password": USER_PASSWORD},
    )
    assert_status(r, 400, "POST /api/auth/restablecer-password")

    # --- Admin: roles, permisos, usuarios ---
    r = api.get("/api/admin/permissions")
    assert_status(r, 200, "GET /api/admin/permissions")
    permissions = r.json()
    assert permissions
    perm_ids = [p["id"] for p in permissions[:3]]

    r = api.get("/api/admin/roles")
    assert_status(r, 200, "GET /api/admin/roles")
    roles = r.json()
    op_role = next(x for x in roles if x["name"] == SYSTEM_ROLE_OPERADOR)
    r = api.get(f"/api/admin/roles/{op_role['id']}")
    assert_status(r, 200, "GET /api/admin/roles/{role_id}")

    r = api.post(
        "/api/admin/roles",
        json={
            "name": f"e2e_role_{tag}",
            "description": "Rol e2e SQL Server",
            "permission_ids": perm_ids,
        },
    )
    assert_status(r, 201, "POST /api/admin/roles")
    e2e_role = r.json()

    r = api.patch(
        f"/api/admin/roles/{e2e_role['id']}",
        json={"description": "Rol e2e actualizado"},
    )
    assert_status(r, 200, "PATCH /api/admin/roles/{role_id}")

    r = api.get(f"/api/admin/roles/{e2e_role['id']}/mcp-grants")
    assert_status(r, 200, "GET /api/admin/roles/{id}/mcp-grants")
    grants_out = r.json()
    put_grants = [
        {
            "mcp_server_id": item["mcp_server_id"],
            "access_level": "none",
            "tool_ids": [],
        }
        for item in grants_out.get("items", [])
    ]
    r = api.put(
        f"/api/admin/roles/{e2e_role['id']}/mcp-grants",
        json={"grants": put_grants},
    )
    assert_status(r, 200, "PUT /api/admin/roles/{id}/mcp-grants")

    r = api.get("/api/admin/users")
    assert_status(r, 200, "GET /api/admin/users")
    assert r.json()["total"] >= 1

    r = api.get("/api/admin/users?q=cwp&is_active=true")
    assert_status(r, 200, "GET /api/admin/users ILIKE+boolean")
    assert r.json()["total"] >= 1

    r = api.get(f"/api/admin/users/{admin_id}")
    assert_status(r, 200, "GET /api/admin/users/{user_id}")

    r = api.post(
        "/api/admin/users",
        json={
            "email": f"e2e.user.{tag}@example.com",
            "password": USER_PASSWORD,
            "first_name": "E2E",
            "last_name": "User",
            "role_id": op_role["id"],
        },
    )
    assert_status(r, 201, "POST /api/admin/users")
    created_user = r.json()
    user_id = created_user["id"]

    r = api.patch(f"/api/admin/users/{user_id}", json={"first_name": "E2E-Patch"})
    assert_status(r, 200, "PATCH /api/admin/users/{user_id}")
    assert r.json()["first_name"] == "E2E-Patch"

    r = api.post(
        f"/api/admin/users/{user_id}/reset-password",
        json={"new_password": NEW_PASSWORD, "require_change_on_login": False},
    )
    assert_status(r, 200, "POST /api/admin/users/{id}/reset-password")

    r = api.post(
        f"/api/admin/users/{user_id}/deactivate",
        json={"reason": "e2e sql server"},
    )
    assert_status(r, 200, "POST /api/admin/users/{id}/deactivate")
    assert r.json()["is_active"] is False

    disposable_email = f"e2e.del.{tag}@example.com"
    r = api.post(
        "/api/admin/users",
        json={
            "email": disposable_email,
            "password": USER_PASSWORD,
            "first_name": "Del",
            "last_name": "Me",
            "role_id": op_role["id"],
        },
    )
    assert_status(r, 201, "POST usuario desechable")

    pwd_email = f"e2e.pwd.{tag}@example.com"
    r = api.post(
        "/api/admin/users",
        json={
            "email": pwd_email,
            "password": USER_PASSWORD,
            "first_name": "Pwd",
            "last_name": "Change",
            "role_id": op_role["id"],
        },
    )
    assert_status(r, 201, "POST usuario change-password")

    # --- Platform catálogo ---
    r = api.get("/api/platform/runtime")
    assert_status(r, 200, "GET /api/platform/runtime")
    runtime = r.json()
    r = api.patch(
        "/api/platform/runtime",
        json={"runs_max_rounds_per_advance": runtime["runs_max_rounds_per_advance"]},
    )
    assert_status(r, 200, "PATCH /api/platform/runtime")
    assert r.json()["runs_max_rounds_per_advance"] == runtime["runs_max_rounds_per_advance"]

    r = api.get("/api/platform/llm/status")
    assert_status(r, 200, "GET /api/platform/llm/status")

    r = api.post("/api/platform/llm/ping")
    assert_status(r, {200, 400, 502, 503}, "POST /api/platform/llm/ping")
    assert_not_sql_crash(r, "POST /api/platform/llm/ping")

    r = api.post("/api/platform/mcp-cache/clear")
    assert_status(r, 200, "POST /api/platform/mcp-cache/clear")

    r = api.get("/api/platform/dashboard/summary")
    assert_status(r, 200, "GET /api/platform/dashboard/summary")
    dash = r.json()
    assert "usage" in dash and "ops" in dash and "by_agent" in dash

    r = api.get("/api/platform/llm-prices")
    assert_status(r, 200, "GET /api/platform/llm-prices")
    r = api.post(
        "/api/platform/llm-prices",
        json={
            "deployment": f"e2e-model-{tag}",
            "input_per_1m": 0.5,
            "output_per_1m": 2.0,
            "cached_per_1m": 0.1,
            "currency": "USD",
        },
    )
    assert_status(r, 200, "POST /api/platform/llm-prices")
    assert r.json().get("deployment") == f"e2e-model-{tag}"
    summary = dash.get("ops") if isinstance(dash.get("ops"), dict) and "agents_total" in dash["ops"] else dash
    assert "agents_total" in summary
    assert "agents_enabled" in summary

    r = api.post(
        "/api/platform/skills",
        json={
            "slug": f"e2e_skill_{tag}",
            "name": f"Skill e2e {tag}",
            "summary": "Capacidad de prueba SQL Server",
            "flujo": ["paso-1"],
            "reglas": ["regla-e2e"],
        },
    )
    assert_status(r, {200, 201}, "POST /api/platform/skills")
    skill_slug = r.json()["slug"]

    r = api.get("/api/platform/skills")
    assert_status(r, 200, "GET /api/platform/skills")
    r = api.get(f"/api/platform/skills/{skill_slug}")
    assert_status(r, 200, "GET /api/platform/skills/{slug}")
    r = api.patch(f"/api/platform/skills/{skill_slug}", json={"summary": "actualizada"})
    assert_status(r, 200, "PATCH /api/platform/skills/{slug}")
    r = api.post(f"/api/platform/skills/{skill_slug}/publish")
    assert_status(r, 200, "POST /api/platform/skills/{slug}/publish")
    r = api.post(f"/api/platform/skills/{skill_slug}/rollback", json={"version_index": 0})
    assert_status(r, {200, 400}, "POST /api/platform/skills/{slug}/rollback")
    r = api.post(f"/api/platform/skills/{skill_slug}/archive")
    assert_status(r, 200, "POST /api/platform/skills/{slug}/archive")

    r = api.post(
        "/api/platform/skills",
        json={"slug": f"e2e_skill_del_{tag}", "name": f"Skill borrar {tag}"},
    )
    assert_status(r, {200, 201}, "POST skill borrador")
    r = api.delete(f"/api/platform/skills/{r.json()['slug']}")
    assert_status(r, 204, "DELETE /api/platform/skills/{slug}")

    r = api.post(
        "/api/platform/knowledge",
        json={
            "slug": f"e2e_know_{tag}",
            "name": f"Doc e2e {tag}",
            "type": "criterio",
            "summary": "JSON PortableJSON",
            "when_use": ["pruebas"],
            "not_for": ["prod"],
        },
    )
    assert_status(r, {200, 201}, "POST /api/platform/knowledge")
    know_slug = r.json()["slug"]
    r = api.get("/api/platform/knowledge")
    assert_status(r, 200, "GET /api/platform/knowledge")
    r = api.get(f"/api/platform/knowledge/{know_slug}")
    assert_status(r, 200, "GET /api/platform/knowledge/{slug}")
    r = api.patch(f"/api/platform/knowledge/{know_slug}", json={"summary": "doc actualizado"})
    assert_status(r, 200, "PATCH /api/platform/knowledge/{slug}")
    r = api.post(f"/api/platform/knowledge/{know_slug}/publish")
    assert_status(r, 200, "POST /api/platform/knowledge/{slug}/publish")
    r = api.post(f"/api/platform/knowledge/{know_slug}/rollback", json={"version_index": 0})
    assert_status(r, {200, 400}, "POST /api/platform/knowledge/{slug}/rollback")
    r = api.post(f"/api/platform/knowledge/{know_slug}/archive")
    assert_status(r, 200, "POST /api/platform/knowledge/{slug}/archive")

    r = api.post(
        "/api/platform/knowledge",
        json={"slug": f"e2e_know_del_{tag}", "name": f"Doc borrar {tag}", "type": "criterio"},
    )
    assert_status(r, {200, 201}, "POST knowledge borrador")
    r = api.delete(f"/api/platform/knowledge/{r.json()['slug']}")
    assert_status(r, 204, "DELETE /api/platform/knowledge/{slug}")

    r = api.post(
        "/api/platform/mcp-servers",
        json={
            "slug": f"e2e-mcp-{tag}",
            "name": f"MCP e2e {tag}",
            "host": "127.0.0.1",
            "port": 1,
            "path": "/sse",
            "tls": False,
            "enabled": True,
            "simulated": True,
        },
    )
    assert_status(r, 201, "POST /api/platform/mcp-servers")
    mcp_slug = r.json()["slug"]
    r = api.get("/api/platform/mcp-servers")
    assert_status(r, 200, "GET /api/platform/mcp-servers")
    r = api.get("/api/platform/mcp-servers/runtime")
    assert_status(r, 200, "GET /api/platform/mcp-servers/runtime")
    r = api.get(f"/api/platform/mcp-servers/{mcp_slug}")
    assert_status(r, 200, "GET /api/platform/mcp-servers/{slug}")
    r = api.patch(f"/api/platform/mcp-servers/{mcp_slug}", json={"name": f"MCP e2e {tag} patch"})
    assert_status(r, 200, "PATCH /api/platform/mcp-servers/{slug}")
    r = api.post(f"/api/platform/mcp-servers/{mcp_slug}/toggle", json={"enabled": False})
    assert_status(r, 200, "POST /api/platform/mcp-servers/{slug}/toggle")
    r = api.post(f"/api/platform/mcp-servers/{mcp_slug}/toggle", json={"enabled": True})
    assert_status(r, 200, "POST toggle on")
    r = api.post(f"/api/platform/mcp-servers/{mcp_slug}/ping")
    assert_not_sql_crash(r, "POST mcp ping")
    assert_status(r, {200, 400, 502, 503, 504}, "POST /api/platform/mcp-servers/{slug}/ping")
    r = api.post(f"/api/platform/mcp-servers/{mcp_slug}/discover")
    assert_not_sql_crash(r, "POST mcp discover")
    assert_status(r, {200, 400, 502, 503, 504}, "POST /api/platform/mcp-servers/{slug}/discover")
    tools = (api.get(f"/api/platform/mcp-servers/{mcp_slug}").json() or {}).get("tools") or []
    if not tools:
        from app.models.mcp_server import McpServer
        from app.models.mcp_tool import McpTool

        session = SessionLocal()
        try:
            server = session.query(McpServer).filter(McpServer.slug == mcp_slug).one()
            session.add(McpTool(server_id=server.id, slug=f"e2e-tool-{tag}", name=f"e2e_tool_{tag}"))
            session.commit()
        finally:
            session.close()
        tools = (api.get(f"/api/platform/mcp-servers/{mcp_slug}").json() or {}).get("tools") or []
    tool_slug = tools[0]["slug"]
    r = api.patch(
        f"/api/platform/mcp-servers/{mcp_slug}/tools/{tool_slug}",
        json={"governance": "read"},
    )
    assert_status(r, 200, "PATCH /api/platform/mcp-servers/{slug}/tools/{tool_slug}")
    r = api.patch(
        f"/api/platform/mcp-servers/{mcp_slug}/tools",
        json={"items": [{"slug": tool_slug, "governance": "write"}]},
    )
    assert_status(r, 200, "PATCH /api/platform/mcp-servers/{slug}/tools")
    assert r.json().get("updated") == 1

    r = api.post(
        "/api/platform/agents",
        json={
            "name": f"E2E Agent {tag}",
            "mission": "Validar persistencia SQL Server",
            "reglas": ["No inventar datos"],
            "alcance": ["e2e"],
            "enabled": True,
            "mode": "chat",
        },
    )
    assert_status(r, 201, "POST /api/platform/agents")
    agent = r.json()
    agent_slug = agent["slug"]

    r = api.get("/api/platform/agents")
    assert_status(r, 200, "GET /api/platform/agents")
    r = api.get(f"/api/platform/agents/{agent_slug}")
    assert_status(r, 200, "GET /api/platform/agents/{slug}")
    r = api.patch(
        f"/api/platform/agents/{agent_slug}",
        json={"owner_user_id": admin_id, "alcance": ["e2e", "mssql"]},
    )
    assert_status(r, 200, "PATCH /api/platform/agents/{slug}")

    r = api.get(f"/api/platform/agents/{agent_slug}/access")
    assert_status(r, 200, "GET /api/platform/agents/{slug}/access")
    r = api.put(
        f"/api/platform/agents/{agent_slug}/access",
        json=[{"principal_type": "role", "principal_id": op_role["id"], "level": "use"}],
    )
    assert_status(r, 200, "PUT /api/platform/agents/{slug}/access")

    r = api.post(f"/api/platform/agents/{agent_slug}/duplicate")
    assert_status(r, 201, "POST /api/platform/agents/{slug}/duplicate")
    dup_slug = r.json()["slug"]
    r = api.delete(f"/api/platform/agents/{dup_slug}")
    assert_status(r, 204, "DELETE /api/platform/agents/{slug}")

    # --- Inbox + auditoría (persistencia de sesiones/mensajes) ---
    r = api.get("/api/inbox/summary")
    assert_status(r, 200, "GET /api/inbox/summary")
    r = api.get("/api/inbox/agents")
    assert_status(r, 200, "GET /api/inbox/agents")
    consultable = {a["slug"] for a in r.json()}
    assert agent_slug in consultable

    r = api.post("/api/inbox/sessions", json={"agent_slug": agent_slug})
    assert_status(r, 200, "POST /api/inbox/sessions")
    session = r.json()
    session_id = session["id"]
    r = api.get(f"/api/inbox/sessions/{session_id}")
    assert_status(r, 200, "GET /api/inbox/sessions/{session_id}")

    r = api.post(
        f"/api/inbox/sessions/{session_id}/messages",
        json={"text": "ping e2e sql server"},
    )
    assert_not_sql_crash(r, "POST inbox messages")
    assert_status(r, {200, 400, 502, 503}, "POST /api/inbox/sessions/{id}/messages")

    r = api.post(
        f"/api/inbox/sessions/{session_id}/messages/stream",
        json={"text": "stream e2e"},
    )
    assert_not_sql_crash(r, "POST inbox stream")
    assert_status(r, {200, 400, 502, 503}, "POST /api/inbox/sessions/{id}/messages/stream")

    r = api.get("/api/audit/events?limit=20")
    assert_status(r, 200, "GET /api/audit/events")
    r = api.get("/api/audit/events?limit=20&chat_errors_only=true")
    assert_status(r, 200, "GET /api/audit/events chat_errors_only")

    r = api.delete(f"/api/platform/mcp-servers/{mcp_slug}")
    assert_status(r, {204, 400}, "DELETE /api/platform/mcp-servers/{slug}")

    r = api.delete(f"/api/admin/roles/{e2e_role['id']}")
    assert_status(r, 204, "DELETE /api/admin/roles/{role_id}")

    r = api.logout()
    assert_status(r, 204, "POST /api/auth/logout")

    api.login(pwd_email, USER_PASSWORD)
    r = api.post(
        "/api/auth/change-password",
        json={"current_password": USER_PASSWORD, "new_password": NEW_PASSWORD},
    )
    assert_status(r, 200, "POST /api/auth/change-password")
    api.logout()

    api.login(disposable_email, USER_PASSWORD)
    r = api.delete("/api/auth/delete-account")
    assert_status(r, 204, "DELETE /api/auth/delete-account")


def test_runs_endpoints_e2e(api: Tracker, monkeypatch):
    """Motor de ciclos por API con LLM falso: lanzar → datos → aprobación → espera → fin."""
    import json as _json

    from app.services import agent_run_engine as _engine

    class _Fn:
        def __init__(self, name, args):
            self.name = name
            self.arguments = _json.dumps(args, ensure_ascii=False)

    class _Call:
        def __init__(self, name, args):
            self.id = f"call_{_uid()}"
            self.function = _Fn(name, args)

    class _Msg:
        def __init__(self, content=None, tool_calls=None):
            self.content = content
            self.tool_calls = tool_calls or None

    class _Resp:
        def __init__(self, msg):
            self.choices = [type("C", (), {"message": msg})()]

    queue = [
        _Msg(tool_calls=[_Call("solicitar_datos", {"peticiones": [{"key": "fecha", "prompt": "Confirma la fecha"}]})]),
        _Msg(tool_calls=[_Call("solicitar_aprobacion", {"key": "vb", "titulo": "Visto bueno", "contexto": "Revisa el perímetro."})]),
        _Msg(tool_calls=[_Call("programar_espera", {"horas": 1, "motivo": "réplica nocturna"})]),
        _Msg(tool_calls=[_Call("finalizar_ciclo", {"resumen": "Ciclo e2e terminado", "exito": True})]),
        # Tras el mensaje que cancela el cierre: marca un hito y vuelve a proponer cierre.
        _Msg(tool_calls=[
            _Call("marcar_hito", {"titulo": "Revisión A-2 completada"}),
            _Call("finalizar_ciclo", {"resumen": "Cerrado tras revisar A-2", "exito": True}),
        ]),
        # Para el run de abort:
        _Msg(tool_calls=[_Call("solicitar_aprobacion", {"key": "vb2", "titulo": "VB2", "contexto": "revisa"})]),
        # Para el run de retry (texto sin control agota rondas → escalated) + cierre tras retry:
    ]
    queue += [_Msg(content=f"pensando {i}") for i in range(12)]
    queue.append(_Msg(tool_calls=[_Call("finalizar_ciclo", {"resumen": "Cerrado tras retry", "exito": True})]))
    monkeypatch.setattr(_engine, "_chat_completion_with_retry", lambda messages, **kw: _Resp(queue.pop(0)))

    tag = _uid()
    api.login(ADMIN_EMAIL, ADMIN_PASSWORD)
    r = api.post(
        "/api/platform/agents",
        json={
            "name": f"E2E Ciclo {tag}",
            "mission": "Proceso de ensayo e2e",
            "enabled": True,
            "mode": "reactive",
            "checkpoint_config": {
                "type": "autonomous",
                "approvers": ["cwp"],
                "max_turns": 10,
                "max_rounds_per_advance": 10,
            },
        },
    )
    assert_status(r, 201, "POST /api/platform/agents (ejecutable)")
    slug = r.json()["slug"]
    assert r.json()["checkpoint_config"]["type"] == "autonomous"

    # Lanzamiento multipart con un fichero adjunto: su referencia entra al contexto.
    perimetro_bytes = "activo;estado\nA-1;ok\nA-2;revisar\n".encode("utf-8")
    r = api.post(
        f"/api/agents/{slug}/runs",
        data={"message": "ciclo e2e", "file_keys": '["excel_perimetro"]'},
        files=[("files", ("perimetro.csv", perimetro_bytes, "text/csv"))],
    )
    assert_status(r, 200, "POST /api/agents/{slug}/runs")
    run = r.json()
    run_id = run["id"]
    assert run["status"] == "waiting_input"
    import hashlib as _hashlib

    perimetro_sha = _hashlib.sha256(perimetro_bytes).hexdigest()
    assert run["context"]["excel_perimetro"]["sha256"] == perimetro_sha
    launch_file_id = run["context"]["excel_perimetro"]["file_id"]
    assert any(f["id"] == launch_file_id for f in run["files"])

    # Subida de aportación y descarga con bytes idénticos (hash intacto).
    r = api.post(
        f"/api/runs/{run_id}/files",
        data={"context_key": "aportacion_extra"},
        files={"file": ("notas.txt", b"nota de prueba e2e", "text/plain")},
    )
    assert_status(r, 200, "POST /api/runs/{run_id}/files")
    uploaded = r.json()
    assert uploaded["ref"]["file_id"] == uploaded["id"]

    r = api.get(f"/api/runs/{run_id}/files/{uploaded['id']}/download")
    assert_status(r, 200, "GET /api/runs/{run_id}/files/{file_id}/download")
    assert r.content == b"nota de prueba e2e"
    assert _hashlib.sha256(r.content).hexdigest() == uploaded["sha256"]

    r = api.get(f"/api/runs/{run_id}/files/{launch_file_id}/download")
    assert_status(r, 200, "download del adjunto de lanzamiento")
    assert r.content == perimetro_bytes

    r = api.get(f"/api/runs/{run_id}/trace/download")
    assert_status(r, 200, "GET /api/runs/{run_id}/trace/download")
    trace_txt = r.content.decode("utf-8")
    assert "CWP · TRAZABILIDAD DE CICLO" in trace_txt
    assert run["correlation_id"] in trace_txt
    assert "solicitar_datos" in trace_txt

    r = api.get(f"/api/agents/{slug}/runs")
    assert_status(r, 200, "GET /api/agents/{slug}/runs")
    assert any(x["id"] == run_id for x in r.json())

    r = api.get(f"/api/runs/{run_id}")
    assert_status(r, 200, "GET /api/runs/{run_id}")

    r = api.post(f"/api/runs/{run_id}/inputs", json={"values": {"fecha": "2026-09-01"}})
    assert_status(r, 200, "POST /api/runs/{run_id}/inputs")
    run = r.json()
    assert run["status"] == "waiting_approval"
    approval_id = run["waiting_on"]["approval_id"]

    r = api.post(
        f"/api/runs/{run_id}/approvals/{approval_id}",
        json={"verdict": "ok", "payload": {"excluir": ["X-1"]}, "comment": "adelante"},
    )
    assert_status(r, 200, "POST /api/runs/{run_id}/approvals/{approval_id}")
    run = r.json()
    assert run["status"] == "sleeping"
    assert run["context"]["vb"]["datos"] == {"excluir": ["X-1"]}

    # El agente PROPONE el cierre: queda pendiente de la persona (o del plazo).
    r = api.post(f"/api/runs/{run_id}/resume")
    assert_status(r, 200, "POST /api/runs/{run_id}/resume")
    run = r.json()
    assert run["status"] == "pending_close"
    assert run["waiting_on"]["auto_close_at"]

    # Detener solo aplica a un ciclo trabajando: sobre uno suspendido, 409.
    r = api.post(f"/api/runs/{run_id}/pause")
    assert_status(r, 409, "POST /api/runs/{run_id}/pause sobre ciclo no running")

    # Escribir al ciclo con cierre propuesto lo CANCELA; el agente marca un
    # hito y vuelve a proponer el cierre.
    r = api.post(
        f"/api/runs/{run_id}/messages",
        data={"text": "revisa también el activo A-2 antes de cerrar"},
        files=[("files", ("nota_a2.txt", b"detalle del activo A-2", "text/plain"))],
    )
    assert_status(r, 200, "POST /api/runs/{run_id}/messages")
    run = r.json()
    assert run["status"] == "pending_close"
    assert run["summary"] == "Cerrado tras revisar A-2"
    assert any(s["kind"] == "user_message" for s in run["steps"])
    assert any(s["kind"] == "hito" for s in run["steps"])
    assert any(f["filename"] == "nota_a2.txt" for f in run["files"])

    # La persona confirma el cierre.
    r = api.post(f"/api/runs/{run_id}/close")
    assert_status(r, 200, "POST /api/runs/{run_id}/close")
    assert r.json()["status"] == "completed"

    # Abort sobre un segundo run.
    r = api.post(f"/api/agents/{slug}/runs", data={"dry_run": "false"})
    assert_status(r, 200, "POST runs (segundo)")
    run2_id = r.json()["id"]
    assert r.json()["status"] == "waiting_approval"
    r = api.post(f"/api/runs/{run2_id}/abort")
    assert_status(r, 200, "POST /api/runs/{run_id}/abort")
    assert r.json()["status"] == "aborted"

    # Retry sobre un run escalado (el LLM no invoca tools de control).
    r = api.post(f"/api/agents/{slug}/runs", data={"dry_run": "false"})
    assert_status(r, 200, "POST runs (tercero)")
    run3 = r.json()
    assert run3["status"] == "escalated"
    r = api.post(f"/api/runs/{run3['id']}/retry")
    assert_status(r, 200, "POST /api/runs/{run_id}/retry")
    assert r.json()["status"] == "pending_close"

    # Tick: sin token configurado, siempre 403.
    r = api.post("/api/runs/tick")
    assert_status(r, 403, "POST /api/runs/tick sin token")

    api.logout()


def test_openapi_routes_were_exercised(api: Tracker):
    """Falla si algún path de la API no se ha llamado en el e2e anterior."""
    spec = api.client.get("/openapi.json").json()
    skip = {
        ("GET", "/docs"),
        ("GET", "/redoc"),
        ("GET", "/openapi.json"),
        ("GET", "/docs/oauth2-redirect"),
    }
    missing: list[str] = []
    for path, methods in spec["paths"].items():
        for method in methods:
            key = (method.upper(), path)
            if method.upper() not in {"GET", "POST", "PUT", "PATCH", "DELETE"}:
                continue
            if key in skip:
                continue
            if not _covered(api.hits, method, path):
                missing.append(f"{method.upper()} {path}")
    assert not missing, "Endpoints sin e2e:\n" + "\n".join(missing)
