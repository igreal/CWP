"""Guardarraíl de literales: un identificador que no consta se rechaza en ciclo, no en chat."""
from __future__ import annotations

import json
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import get_password_hash
from app.models.agent import Agent, AgentMcpGrant, AgentMcpToolGrant
from app.models.agent_run import AgentRun
from app.models.conversation import ConversationSession
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool
from app.models.user import User
from app.services import agent_run_engine
from app.services.agent_run_engine import add_step
from app.services.agent_run_service import create_run, provide_inputs
from app.services.citation_guard import literal_args_guard_error
from app.services.mcp_artifacts import store_tool_result
from app.services.run_file_storage import reset_run_file_storage


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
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


class FakeLLM:
    def __init__(self, responses):
        self.responses = list(responses)

    def __call__(self, messages, **kwargs):
        if not self.responses:
            return type("R", (), {"choices": [type("C", (), {"message": _FakeMsg(content="sin guion")})()]})()
        msg = self.responses.pop(0)
        return type("R", (), {"choices": [type("C", (), {"message": msg})()]})()


def _mk_user(db, tag: str) -> User:
    user = User(
        email=f"lit.{tag}@example.com",
        hashed_password=get_password_hash("DemoValid1!"),
        first_name="Lit",
        last_name="Guard",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    return user


def _mk_agent(db, tag: str) -> Agent:
    agent = Agent(
        slug=f"lit_{tag}",
        name="Agente Literal",
        enabled=True,
        mode="reactive",
        mission="No transportar identificadores a mano.",
        routing_users=[],
        checkpoint_config={"type": "autonomous", "approvers": ["isabel"]},
    )
    db.add(agent)
    db.flush()
    return agent


def _grant_tool(db, agent: Agent, tag: str, name: str = "consultar_detalle") -> McpServer:
    server = McpServer(slug=f"origen_lit_{tag}", name="Origen", status="activo")
    db.add(server)
    db.flush()
    db.add(McpTool(
        server_id=server.id, slug=f"{name}_{tag}", name=name,
        description=name, governance="read",
        input_schema={"type": "object", "properties": {"ids": {"type": "string"}}},
    ))
    db.add(AgentMcpGrant(agent_id=agent.id, mcp_server_id=server.id, access_level="all"))
    db.flush()
    return server


REAL_CODE = "SU-000-042-895-155"
CORRUPT_CODE = "SU-000-042-042-895-155"
OTHER_CODE = "PK-000-042-044-161"


def test_unknown_literal_token_is_rejected_and_points_to_ref(db):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    run = AgentRun(
        agent_id=agent.id, created_by=user.id,
        correlation_id=f"corr-lit-{tag}", status="running", context={},
    )
    db.add(run)
    db.flush()
    step = add_step(db, run, "tool_call", "listar_origen", detail={"ok": True, "tool": "listar_origen"})
    store_tool_result(run, step.seq, json.dumps({
        "ok": True,
        "data": {"ok": True, "filas": [{"COL_ID": REAL_CODE}], "total": 1},
    }))
    db.flush()

    err = literal_args_guard_error(db, run, agent, {"ids": CORRUPT_CODE})
    assert err is not None
    assert f"`{CORRUPT_CODE}`" in err
    assert "no consta" in err
    assert '"desde":"paso:N"' in err
    assert '"columna":"X"' in err


def test_literal_whose_tokens_constan_passes(db):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    run = AgentRun(
        agent_id=agent.id, created_by=user.id,
        correlation_id=f"corr-litok-{tag}", status="running", context={},
    )
    db.add(run)
    db.flush()
    step = add_step(db, run, "tool_call", "listar_origen", detail={"ok": True, "tool": "listar_origen"})
    store_tool_result(run, step.seq, json.dumps({
        "ok": True,
        "data": {"ok": True, "filas": [{"COL_ID": REAL_CODE}], "total": 1},
    }))
    db.flush()
    assert literal_args_guard_error(db, run, agent, {"ids": REAL_CODE}) is None


def test_literal_from_person_input_passes(db, monkeypatch):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    db.commit()
    monkeypatch.setattr(
        agent_run_engine,
        "_chat_completion_with_retry",
        FakeLLM([
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_datos",
                {"peticiones": [{"key": "codigo", "prompt": "Indica el código"}]},
            )]),
            _FakeMsg(tool_calls=[_FakeToolCall(
                "finalizar_ciclo", {"resumen": "dato recibido", "exito": False},
            )]),
        ]),
    )
    run = create_run(db, agent, user)
    assert run.status == "waiting_input"
    err = literal_args_guard_error(db, run, agent, {"ids": REAL_CODE})
    assert err is not None
    run = provide_inputs(db, run, user, {"codigo": REAL_CODE})
    err = literal_args_guard_error(db, run, agent, {"ids": REAL_CODE})
    assert err is None


def test_chat_does_not_apply_literal_guard(db, monkeypatch):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    server = _grant_tool(db, agent, tag)
    db.commit()
    db.refresh(server)
    session = ConversationSession(
        user_id=user.id, agent_id=agent.id,
        correlation_id=f"chat-lit-{tag}", status="active",
    )
    db.add(session)
    db.flush()

    from app.services.agent_chat_engine import _execute_tool

    monkeypatch.setattr(settings, "MCP_LIVE_ENABLED", False)
    content, _label, denied = _execute_tool(
        "consultar_detalle",
        {"ids": CORRUPT_CODE},
        {"consultar_detalle": server},
        db=db, session=session, agent=agent,
    )
    assert denied is False
    payload = json.loads(content)
    assert payload["ok"] is False
    assert "no consta" not in (payload.get("error") or "")
    assert "MCP_LIVE" in (payload.get("error") or "")


def test_repro_krl_2026_0906_step23_fails_aloud(db, monkeypatch):
    """krl-2026-0906-144035-92bf: la referencia falla; el literal corrupto no pasa."""
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    server = McpServer(slug=f"origen_repro_{tag}", name="Origen", status="activo")
    db.add(server)
    db.flush()
    tools = []
    for name in ("listar_origen", "consultar_detalle"):
        tool = McpTool(
            server_id=server.id, slug=f"{name}_{tag}", name=name,
            description=name, governance="read",
            input_schema={"type": "object", "properties": {"ids": {"type": "string"}}},
        )
        db.add(tool)
        tools.append(tool)
    db.flush()
    db.add(AgentMcpGrant(agent_id=agent.id, mcp_server_id=server.id, access_level="custom"))
    for tool in tools:
        db.add(AgentMcpToolGrant(agent_id=agent.id, mcp_tool_id=tool.id))
    db.commit()

    seen: list[dict] = []

    def capture(_server, name, args):
        seen.append({"name": name, "args": dict(args)})
        if name == "listar_origen":
            return {
                "ok": True,
                "data": {
                    "ok": True,
                    "filas": [
                        {"COD_INMUEBLE_COMPLETO": OTHER_CODE, "EXTRA": "x"},
                        {"COD_INMUEBLE_COMPLETO": REAL_CODE, "EXTRA": "x"},
                    ],
                    "total": 2,
                },
            }
        return {"ok": True, "data": {"ok": True, "filas": [], "total": 0}}

    from app.services import agent_chat_engine

    monkeypatch.setattr(agent_chat_engine, "call_mcp_tool", capture)
    monkeypatch.setattr(settings, "MCP_LIVE_ENABLED", True)
    monkeypatch.setattr(
        agent_run_engine,
        "_chat_completion_with_retry",
        FakeLLM([
            _FakeMsg(tool_calls=[_FakeToolCall("listar_origen", {})]),
            _FakeMsg(tool_calls=[_FakeToolCall(
                "consultar_detalle",
                {"ids": {"desde": "paso:3", "columna": "CODIGO_INMUEBLE_COMPLETO"}},
            )]),
            _FakeMsg(tool_calls=[_FakeToolCall(
                "consultar_detalle",
                {"ids": f"{OTHER_CODE},{CORRUPT_CODE}"},
            )]),
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_datos",
                {"peticiones": [{"key": "aclara", "prompt": "Necesito el dato del paso"}]},
            )]),
        ]),
    )

    run = create_run(db, agent, user)
    detail_steps = [
        s for s in run.steps
        if (s.detail or {}).get("tool") == "consultar_detalle"
    ]
    assert len(detail_steps) >= 2
    wrong_col = detail_steps[0]
    assert wrong_col.detail.get("ok") is False
    err_col = wrong_col.detail.get("error") or ""
    assert "CODIGO_INMUEBLE_COMPLETO" in err_col
    assert "columnas disponibles:" in err_col
    assert "COD_INMUEBLE_COMPLETO" in err_col

    literal_step = detail_steps[1]
    assert literal_step.detail.get("ok") is False
    err_lit = literal_step.detail.get("error") or ""
    assert CORRUPT_CODE in err_lit
    assert "no consta" in err_lit
    assert '"desde":"paso:N"' in err_lit
    assert literal_step.detail.get("args_via", {}).get("ids") == "literal"
    assert not any(item["name"] == "consultar_detalle" for item in seen)
    assert run.status == "waiting_input"
