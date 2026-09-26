"""Trazabilidad de ciclo: snapshot, hilo LLM y descarga solo-admin."""
from __future__ import annotations

import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.permissions_catalog import ensure_permissions_catalog
from app.core.security import get_password_hash
from app.core.system_role_permissions import SYSTEM_ROLE_OPERADOR, ensure_system_roles_permissions
from app.main import app
from app.models.agent import Agent
from app.models.role import Role
from app.models.skill import Skill
from app.models.user import User
from app.services import agent_run_engine
from app.services.agent_run_service import create_run, provide_inputs
from app.services.run_file_storage import reset_run_file_storage
from app.services.run_trace_service import (
    load_trace,
    render_run_trace_txt,
    trace_download_filename,
)


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_permissions_catalog(db)
        ensure_system_roles_permissions(db)
        db.commit()
    finally:
        db.close()
    yield


@pytest.fixture(autouse=True)
def memory_storage(monkeypatch):
    monkeypatch.setattr(settings, "RUN_FILES_BACKEND", "memory")
    reset_run_file_storage()
    yield
    reset_run_file_storage()


@pytest.fixture
def db() -> Session:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


class _FakeFunction:
    def __init__(self, name: str, arguments: dict):
        self.name = name
        self.arguments = json.dumps(arguments, ensure_ascii=False)


class _FakeToolCall:
    def __init__(self, name: str, arguments: dict):
        self.id = f"call_{uuid4().hex[:8]}"
        self.function = _FakeFunction(name, arguments)


class _FakeMsg:
    def __init__(self, content=None, tool_calls=None):
        self.content = content
        self.tool_calls = tool_calls or None


class _FakeResponse:
    def __init__(self, msg):
        self.choices = [type("C", (), {"message": msg})()]
        self.usage = type("U", (), {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18})()


class FakeLLM:
    def __init__(self, responses):
        self.responses = list(responses)

    def __call__(self, messages, **kwargs):
        if not self.responses:
            return _FakeResponse(_FakeMsg(content="sin guion"))
        return _FakeResponse(self.responses.pop(0))


def _mk_user(db: Session, tag: str, *, role_name: str | None = None, superadmin: bool = False) -> User:
    role_id = None
    if role_name:
        role = db.query(Role).filter(Role.name == role_name).first()
        role_id = role.id if role else None
    user = User(
        email=f"trace.{tag}@example.com",
        hashed_password=get_password_hash("DemoValid1!"),
        first_name="Trace",
        last_name=tag[:20],
        is_active=True,
        is_verified=True,
        is_superadmin=superadmin,
        role_id=role_id,
    )
    db.add(user)
    db.flush()
    return user


def _mk_agent(db: Session, tag: str) -> Agent:
    skill = Skill(
        slug=f"skill_trace_{tag}",
        name="Skill de ensayo",
        summary="Validar perímetro",
        status="prototipo",
        flujo=["Pedir fecha", "Cerrar"],
        required_tools=["solicitar_datos"],
    )
    db.add(skill)
    agent = Agent(
        slug=f"ciclo_trace_{tag}",
        name="Agente Trazabilidad",
        enabled=True,
        mode="reactive",
        mission="Ejecutar el proceso de ensayo de trazabilidad.",
        reglas=["No inventar fechas"],
        routing_users=[],
        checkpoint_config={"type": "autonomous", "approvers": ["isabel"]},
    )
    db.add(agent)
    db.flush()
    agent.skills.append(skill)
    db.flush()
    return agent


def test_create_run_persists_snapshot_and_prompt(db, monkeypatch):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_datos",
                {"peticiones": [{"key": "fecha_ciclo", "prompt": "Confirma la fecha"}]},
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, user, message="ciclo mensual")
    data = load_trace(run)
    assert data is not None
    assert data["snapshot"]["mission"] == "Ejecutar el proceso de ensayo de trazabilidad."
    assert data["snapshot"]["skills"][0]["name"] == "Skill de ensayo"
    assert data["run"]["correlation_id"] == run.correlation_id
    assert data["advances"]
    prompt = data["advances"][0]["system_prompt"]
    assert "Ejecutar el proceso de ensayo de trazabilidad." in prompt
    assert "Skill de ensayo" in prompt
    tools = {t["name"] for t in data["advances"][0]["tools_offered"]}
    assert "solicitar_datos" in tools
    assert data["advances"][0]["rounds"]
    round0 = data["advances"][0]["rounds"][0]
    assert round0["usage"]["total_tokens"] == 18
    assert any(t["name"] == "solicitar_datos" for t in round0["tools"])

    txt = render_run_trace_txt(db, run)
    assert "KIRIL · TRAZABILIDAD DE CICLO" in txt
    assert run.correlation_id in txt
    assert "Ejecutar el proceso de ensayo de trazabilidad." in txt
    assert "solicitar_datos" in txt
    assert trace_download_filename(run).startswith("trazabilidad-")


def test_human_input_values_land_in_trace(db, monkeypatch):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_datos",
                {"peticiones": [{"key": "fecha_ciclo", "prompt": "Confirma la fecha"}]},
            )]),
            _FakeMsg(tool_calls=[_FakeToolCall(
                "finalizar_ciclo",
                {"resumen": "Hecho", "exito": True},
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, user)
    run = provide_inputs(db, run, user, {"fecha_ciclo": "2026-09-01"})
    data = load_trace(run)
    assert data is not None
    human = data["human_events"]
    assert any(ev.get("kind") == "input" and ev.get("values", {}).get("fecha_ciclo") == "2026-09-01" for ev in human)
    txt = render_run_trace_txt(db, run)
    assert "2026-09-01" in txt


def test_trace_download_forbidden_for_non_admin(db):
    tag = uuid4().hex[:8]
    operator = _mk_user(db, f"op{tag}", role_name=SYSTEM_ROLE_OPERADOR)
    db.commit()

    client = TestClient(app)
    login = client.post("/api/auth/login", json={"email": operator.email, "password": "DemoValid1!"})
    assert login.status_code == 200, login.text
    r = client.get(f"/api/runs/{uuid4()}/trace/download")
    assert r.status_code == 403


def test_trace_download_admin_missing_run_is_404(db):
    tag = uuid4().hex[:8]
    admin = _mk_user(db, f"adm{tag}", superadmin=True)
    db.commit()

    client = TestClient(app)
    login = client.post("/api/auth/login", json={"email": admin.email, "password": "DemoValid1!"})
    assert login.status_code == 200, login.text
    r = client.get(f"/api/runs/{uuid4()}/trace/download")
    assert r.status_code == 404
