"""Tests CRUD de agentes — catálogo, slug, borrado y auditoría."""
from __future__ import annotations

from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.core.permissions_catalog import ensure_permissions_catalog
from app.core.security import get_password_hash
from app.core.system_role_permissions import ensure_system_roles_permissions
from app.main import app
from app.models.agent import Agent, AgentMcpToolGrant
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool
from app.models.agent_run import (
    RUN_STATUS_COMPLETED,
    RUN_STATUS_PAUSED,
    RUN_STATUS_RUNNING,
    RUN_STATUS_WAITING_INPUT,
    AgentRun,
    AgentRunStep,
)
from app.models.audit_event import AuditEvent
from app.models.conversation import ConversationMessage, ConversationSession
from app.models.knowledge_area import KnowledgeArea
from app.models.role import Role
from app.models.skill import Skill
from app.models.user import User
from app.services.agent_catalog_service import (
    AgentDeleteBlockedError,
    STATUS_ARCHIVED,
    archive_agent,
    create_agent,
    delete_agent,
    list_agents,
    restore_agent,
    slugify_name,
    unique_agent_slug,
    update_agent,
)
from app.services.agent_config_audit import audit_agent_config
from app.services.agent_tool_access import normalize_agent_access_level, resolve_agent_tool_access

DEMO_PASSWORD = "DemoValid1!"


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
        if admin_role and not db.query(User).filter(User.email == "test.admin.agents@cognitionworkers.com").first():
            db.add(
                User(
                    email="test.admin.agents@cognitionworkers.com",
                    hashed_password=get_password_hash(DEMO_PASSWORD),
                    first_name="Test",
                    last_name="AdminAgents",
                    role_id=admin_role.id,
                    is_active=True,
                    is_verified=True,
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


@pytest.fixture
def seed_catalog(db: Session):
    skill = db.query(Skill).filter(Skill.slug == "test_skill_crud").first()
    if skill is None:
        skill = Skill(
            slug="test_skill_crud",
            name="Skill test CRUD",
            version="v1",
            status="prototipo",
        )
        db.add(skill)
    area = db.query(KnowledgeArea).filter(KnowledgeArea.slug == "test_area_crud").first()
    if area is None:
        area = KnowledgeArea(
            slug="test_area_crud",
            name="Área test CRUD",
            path_prefix="test_area_crud/",
        )
        db.add(area)
    db.flush()
    return {"skill": skill, "area": area}


def test_slugify_name():
    assert slugify_name("Mario - Consulta") == "mario_consulta"
    assert slugify_name("  ") == "agent"


def test_unique_agent_slug_avoids_collision(db: Session):
    existing = db.query(Agent).filter(Agent.slug == "mario_consulta").first()
    if existing is None:
        db.add(Agent(slug="mario_consulta", name="Existente", enabled=True))
        db.flush()
    generated = unique_agent_slug(db, "Mario Consulta")
    assert generated.startswith("mario_consulta")
    assert generated != "mario_consulta"
    assert db.query(Agent).filter(Agent.slug == generated).first() is None


def test_create_agent_with_associations(db: Session, seed_catalog):
    name = f"Agente Prueba CRUD {uuid4().hex[:6]}"
    agent = create_agent(
        db,
        {
            "name": name,
            "mission": "Ayudar en pruebas.",
            "reglas": ["Regla uno"],
            "skill_slugs": [seed_catalog["skill"].slug],
            "knowledge_grants": [
                {"area_slug": seed_catalog["area"].slug, "access_level": "read"}
            ],
            "enabled": True,
        },
    )
    assert agent.slug.startswith("agente_prueba_crud")
    assert agent.mission == "Ayudar en pruebas."
    assert [s.slug for s in agent.skills] == [seed_catalog["skill"].slug]
    assert [(g.area.slug, g.access_level) for g in agent.knowledge_grants] == [
        (seed_catalog["area"].slug, "read")
    ]


def test_update_agent_identity_and_context(db: Session, seed_catalog):
    owner = _make_user(db, f"owner.agent.{uuid4().hex[:8]}@example.com")
    agent = create_agent(db, {"name": "Temporal Update", "reglas": ["R1"]})
    updated = update_agent(
        db,
        agent,
        {
            "name": "Agente Renombrado",
            "owner_user_id": str(owner.id),
            "alcance": ["Sur"],
            "skill_slugs": [seed_catalog["skill"].slug],
            "knowledge_grants": [],
        },
    )
    assert updated.name == "Agente Renombrado"
    assert updated.owner_user_id == str(owner.id)
    # El texto de responsable se deriva del usuario vinculado (nombre visible).
    assert updated.owner
    assert updated.alcance == ["Sur"]
    assert [s.slug for s in updated.skills] == [seed_catalog["skill"].slug]
    assert updated.knowledge_grants == []


def test_agent_llm_deployment_roundtrip(db: Session):
    agent = create_agent(db, {"name": "Modelo Mini", "reglas": ["R1"], "llm_deployment": "gpt-4.1-mini"})
    assert agent.llm_deployment == "gpt-4.1-mini"
    updated = update_agent(db, agent, {"llm_deployment": "gpt-4.1"})
    assert updated.llm_deployment == "gpt-4.1"
    cleared = update_agent(db, updated, {"llm_deployment": None})
    assert cleared.llm_deployment is None


def test_agent_llm_deployment_rejects_invalid(db: Session):
    with pytest.raises(ValueError, match="deployment válido"):
        create_agent(db, {"name": "Modelo Malo", "reglas": ["R1"], "llm_deployment": "gpt 4"})


def test_update_agent_none_knowledge_grants_no_borra(db: Session, seed_catalog):
    """Un payload incompleto (knowledge_grants=None / omitido) no toca los grants."""
    agent = create_agent(
        db,
        {
            "name": "Grants Intactos",
            "reglas": ["R1"],
            "knowledge_grants": [
                {"area_slug": seed_catalog["area"].slug, "access_level": "read"}
            ],
        },
    )
    updated = update_agent(db, agent, {"name": "Grants Intactos Renombrado"})
    assert updated.name == "Grants Intactos Renombrado"
    assert [(g.area.slug, g.access_level) for g in updated.knowledge_grants] == [
        (seed_catalog["area"].slug, "read")
    ]


def test_create_agent_rejects_unknown_skill(db: Session):
    with pytest.raises(ValueError, match="Capacidad no encontrada"):
        create_agent(db, {"name": "Bad Skill Agent", "skill_slugs": ["no_existe"]})


def _make_user(db: Session, email: str) -> User:
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        user = User(
            email=email,
            hashed_password=get_password_hash(DEMO_PASSWORD),
            first_name="S",
            last_name="O",
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        db.flush()
    # Multiempresa: el responsable debe ser miembro de la empresa
    from app.core.tenancy import require_tenant_id
    from app.models.tenant import TenantMembership
    from app.services.tenant_service import membership

    if membership(db, user.id, require_tenant_id()) is None:
        db.add(TenantMembership(tenant_id=require_tenant_id(), user_id=user.id))
        db.flush()
    return user


def test_delete_agent_removes_conversations(db: Session):
    agent = create_agent(db, {"name": "Agente Con Sesiones"})
    user = _make_user(db, "sess.owner@cognitionworkers.com")
    session = ConversationSession(
        correlation_id="corr-test-delete-conv",
        user_id=user.id,
        agent_id=agent.id,
        status="new",
    )
    db.add(session)
    db.flush()
    db.add(
        ConversationMessage(
            session_id=session.id,
            role="user",
            content_html="<p>hola</p>",
            content_blocks=[],
        )
    )
    db.flush()
    agent_id, session_id = agent.id, session.id

    delete_agent(db, agent)

    assert db.query(Agent).filter(Agent.id == agent_id).first() is None
    assert db.query(ConversationSession).filter(ConversationSession.id == session_id).first() is None
    assert (
        db.query(ConversationMessage).filter(ConversationMessage.session_id == session_id).count()
        == 0
    )


def test_delete_agent_blocked_with_live_running_run(db: Session):
    agent = create_agent(db, {"name": "Agente Ciclo En Ejecucion"})
    db.add(
        AgentRun(
            agent_id=agent.id,
            correlation_id="corr-test-run-lease-vivo",
            status=RUN_STATUS_RUNNING,
            lock_owner="engine-test",
            lock_expires_at=datetime.utcnow() + timedelta(minutes=2),
        )
    )
    db.flush()
    with pytest.raises(AgentDeleteBlockedError):
        delete_agent(db, agent)
    assert db.query(Agent).filter(Agent.id == agent.id).first() is not None


def test_delete_agent_removes_waiting_and_paused_runs(db: Session):
    agent = create_agent(db, {"name": "Agente Ciclos Abiertos"})
    waiting = AgentRun(
        agent_id=agent.id,
        correlation_id="corr-test-run-espera",
        status=RUN_STATUS_WAITING_INPUT,
    )
    paused = AgentRun(
        agent_id=agent.id,
        correlation_id="corr-test-run-pausa",
        status=RUN_STATUS_PAUSED,
    )
    db.add_all([waiting, paused])
    db.flush()
    agent_id, waiting_id, paused_id = agent.id, waiting.id, paused.id

    delete_agent(db, agent)

    assert db.query(Agent).filter(Agent.id == agent_id).first() is None
    assert db.query(AgentRun).filter(AgentRun.id.in_([waiting_id, paused_id])).count() == 0


def test_delete_agent_removes_stale_running_run(db: Session):
    agent = create_agent(db, {"name": "Agente Ciclo Colgado"})
    run = AgentRun(
        agent_id=agent.id,
        correlation_id="corr-test-run-stale",
        status=RUN_STATUS_RUNNING,
        lock_owner=None,
        lock_expires_at=None,
    )
    db.add(run)
    db.flush()
    agent_id, run_id = agent.id, run.id

    delete_agent(db, agent)

    assert db.query(Agent).filter(Agent.id == agent_id).first() is None
    assert db.query(AgentRun).filter(AgentRun.id == run_id).first() is None


def test_delete_agent_removes_finished_runs(db: Session):
    agent = create_agent(db, {"name": "Agente Ciclos Cerrados"})
    run = AgentRun(
        agent_id=agent.id,
        correlation_id="corr-test-run-cerrado",
        status=RUN_STATUS_COMPLETED,
    )
    db.add(run)
    db.flush()
    db.add(AgentRunStep(run_id=run.id, seq=1, kind="llm_turn", title="Turno"))
    db.flush()
    agent_id, run_id = agent.id, run.id

    delete_agent(db, agent)

    assert db.query(Agent).filter(Agent.id == agent_id).first() is None
    assert db.query(AgentRun).filter(AgentRun.id == run_id).first() is None
    assert db.query(AgentRunStep).filter(AgentRunStep.run_id == run_id).count() == 0


def test_delete_agent_without_sessions(db: Session):
    agent = create_agent(db, {"name": "Agente Borrable"})
    slug = agent.slug
    delete_agent(db, agent)
    assert db.query(Agent).filter(Agent.slug == slug).first() is None


def test_delete_agent_detaches_audit_events(db: Session):
    agent = create_agent(db, {"name": "Agente Con Auditoria"})
    audit_agent_config(
        db,
        action="Alta de agente",
        agent_id=agent.id,
        actor_label="admin@test.local",
        slug=agent.slug,
        detail="e2e fk",
    )
    db.commit()
    agent_id = agent.id
    delete_agent(db, agent)
    leftover = db.query(AuditEvent).filter(AuditEvent.detail == "e2e fk").first()
    assert leftover is not None
    assert leftover.agent_id is None
    assert db.query(Agent).filter(Agent.id == agent_id).first() is None


def test_archive_agent_hides_from_list_and_keeps_runs(db: Session):
    agent = create_agent(db, {"name": "Agente A Archivar"})
    run = AgentRun(
        agent_id=agent.id,
        correlation_id="corr-test-archive-keeps-run",
        status=RUN_STATUS_COMPLETED,
    )
    db.add(run)
    db.flush()
    agent_id, run_id, slug = agent.id, run.id, agent.slug

    archived = archive_agent(db, agent)

    assert archived.status == STATUS_ARCHIVED
    assert archived.enabled is False
    assert db.query(AgentRun).filter(AgentRun.id == run_id).first() is not None
    assert all(item.slug != slug for item in list_agents(db))
    assert any(item.slug == slug for item in list_agents(db, include_archived=True))
    assert db.query(Agent).filter(Agent.id == agent_id).first() is not None


def test_restore_agent_returns_to_catalog(db: Session):
    agent = create_agent(db, {"name": "Agente A Restaurar"})
    archived = archive_agent(db, agent)
    slug = archived.slug

    restored = restore_agent(db, archived)

    assert restored.status != STATUS_ARCHIVED
    assert restored.enabled is True
    assert any(item.slug == slug for item in list_agents(db))


def test_update_archived_agent_rejected(db: Session):
    agent = create_agent(db, {"name": "Agente Archivado Intocable"})
    archived = archive_agent(db, agent)
    with pytest.raises(ValueError, match="archivado"):
        update_agent(db, archived, {"mission": "no"})


def test_audit_agent_config_persists(db: Session):
    agent = create_agent(db, {"name": "Agente Audit"})
    audit_agent_config(
        db,
        action="Alta de agente",
        agent_id=agent.id,
        actor_label="admin@test.local",
        slug=agent.slug,
        detail="campos: name",
    )
    event = db.query(AuditEvent).filter(AuditEvent.agent_id == agent.id).first()
    assert event is not None
    assert event.action == "Alta de agente"
    assert event.actor_type == "user"
    assert "cfg-agent-" in event.correlation_id


def test_list_agents_requires_auth(client):
    r = client.get("/api/platform/agents")
    assert r.status_code == 401


@pytest.fixture
def seed_mcp_server(db: Session):
    server = db.query(McpServer).filter(McpServer.slug == "test_mcp_crud").first()
    if server is None:
        server = McpServer(slug="test_mcp_crud", name="MCP Test CRUD", status="activo")
        db.add(server)
        db.flush()
    tool_a = db.query(McpTool).filter(McpTool.server_id == server.id, McpTool.slug == "tool_alpha").first()
    if tool_a is None:
        tool_a = McpTool(
            server_id=server.id,
            slug="tool_alpha",
            name="tool_alpha",
            description="Tool alpha",
            governance="read",
        )
        db.add(tool_a)
    tool_b = db.query(McpTool).filter(McpTool.server_id == server.id, McpTool.slug == "tool_beta").first()
    if tool_b is None:
        tool_b = McpTool(
            server_id=server.id,
            slug="tool_beta",
            name="tool_beta",
            description="Tool beta",
            governance="read",
        )
        db.add(tool_b)
    db.flush()
    return {"server": server, "tool_a": tool_a, "tool_b": tool_b}


def test_normalize_agent_access_level_maps_legacy_read():
    assert normalize_agent_access_level("read") == "all"
    assert normalize_agent_access_level("custom") == "custom"


def test_update_agent_custom_mcp_grant_persists_tool_allowlist(db: Session, seed_mcp_server):
    agent = create_agent(db, {"name": "Agente MCP Custom"})
    updated = update_agent(
        db,
        agent,
        {
            "mcp_grants": [
                {
                    "mcp_slug": seed_mcp_server["server"].slug,
                    "access_level": "custom",
                    "tool_ids": [seed_mcp_server["tool_a"].id],
                }
            ]
        },
    )
    db.refresh(updated)
    assert len(updated.mcp_grants) == 1
    assert updated.mcp_grants[0].access_level == "custom"
    tool_ids = {tg.mcp_tool_id for tg in updated.mcp_tool_grants}
    assert tool_ids == {seed_mcp_server["tool_a"].id}

    access = resolve_agent_tool_access(updated)
    assert access.access_level_by_server[seed_mcp_server["server"].slug] == "custom"
    assert access.is_tool_allowed(seed_mcp_server["tool_a"], seed_mcp_server["server"]) is True
    assert access.is_tool_allowed(seed_mcp_server["tool_b"], seed_mcp_server["server"]) is False


def test_update_agent_custom_mcp_grant_requires_tools(db: Session, seed_mcp_server):
    agent = create_agent(db, {"name": "Agente MCP Invalid"})
    with pytest.raises(ValueError, match="requiere al menos una tool"):
        update_agent(
            db,
            agent,
            {
                "mcp_grants": [
                    {
                        "mcp_slug": seed_mcp_server["server"].slug,
                        "access_level": "custom",
                        "tool_ids": [],
                    }
                ]
            },
        )


def test_update_agent_all_mcp_grant_clears_tool_allowlist(db: Session, seed_mcp_server):
    agent = create_agent(
        db,
        {
            "name": "Agente MCP All",
            "mcp_grants": [
                {
                    "mcp_slug": seed_mcp_server["server"].slug,
                    "access_level": "custom",
                    "tool_ids": [seed_mcp_server["tool_a"].id],
                }
            ],
        },
    )
    assert len(agent.mcp_tool_grants) == 1

    updated = update_agent(
        db,
        agent,
        {
            "mcp_grants": [
                {
                    "mcp_slug": seed_mcp_server["server"].slug,
                    "access_level": "all",
                }
            ]
        },
    )
    db.refresh(updated)
    assert updated.mcp_grants[0].access_level == "all"
    assert db.query(AgentMcpToolGrant).filter(AgentMcpToolGrant.agent_id == agent.id).count() == 0


def test_operador_cannot_create_agent(client):
    db = SessionLocal()
    try:
        role = db.query(Role).filter(Role.name == "operador").first()
        if not db.query(User).filter(User.email == "test.op.agents@example.com").first():
            db.add(
                User(
                    email="test.op.agents@example.com",
                    hashed_password=get_password_hash(DEMO_PASSWORD),
                    first_name="Op",
                    last_name="Agents",
                    role_id=role.id if role else None,
                    is_active=True,
                    is_verified=True,
                )
            )
            db.commit()
    finally:
        db.close()

    login = client.post(
        "/api/auth/login",
        json={"email": "test.op.agents@example.com", "password": DEMO_PASSWORD},
    )
    assert login.status_code == 200
    cookies = login.cookies
    csrf = login.headers.get("X-CSRF-Token") or cookies.get("csrf_token")
    headers = {"X-CSRF-Token": csrf} if csrf else {}
    r = client.post(
        "/api/platform/agents",
        json={"name": "No permitido"},
        cookies=cookies,
        headers=headers,
    )
    assert r.status_code in (403, 503)
