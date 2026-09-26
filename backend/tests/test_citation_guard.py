"""Guardarraíl de citas en tools de control: evidencia de ciclo vs. invención."""
from __future__ import annotations

import json
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import get_password_hash
from app.models.agent import Agent, AgentMcpGrant
from app.models.knowledge_area import AgentKnowledgeGrant, KnowledgeArea
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool
from app.models.user import User
from app.services import agent_run_engine
from app.services.citation_guard import cycle_evidence_tokens
from app.services.knowledge_storage import get_knowledge_storage, reset_knowledge_storage
from app.services.run_file_storage import reset_run_file_storage
from app.services.agent_run_service import create_run


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture(autouse=True)
def memory_stores(monkeypatch):
    monkeypatch.setattr(settings, "RUN_FILES_BACKEND", "memory")
    monkeypatch.setattr(settings, "KNOWLEDGE_BACKEND", "memory")
    reset_run_file_storage()
    reset_knowledge_storage()
    yield
    reset_run_file_storage()
    reset_knowledge_storage()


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


class FakeLLM:
    def __init__(self, responses):
        self.responses = list(responses)
        self.seen_messages = []

    def __call__(self, messages, **kwargs):
        self.seen_messages.append([dict(m) for m in messages])
        if not self.responses:
            return _FakeResponse(_FakeMsg(content="sin guion"))
        return _FakeResponse(self.responses.pop(0))


def _mk_user(db, tag: str) -> User:
    user = User(
        email=f"cite.{tag}@example.com",
        hashed_password=get_password_hash("DemoValid1!"),
        first_name="Cite",
        last_name="Runs",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    return user


def _mk_agent(db, tag: str) -> Agent:
    agent = Agent(
        slug=f"cite_test_{tag}",
        name="Agente Citas",
        enabled=True,
        mode="reactive",
        mission="Citar solo lo que consta.",
        routing_users=[],
        checkpoint_config={"type": "autonomous", "approvers": ["isabel"]},
    )
    db.add(agent)
    db.flush()
    return agent


def _grant_query_tool(db, agent: Agent, tag: str) -> str:
    tool_name = f"consultar_registros_{tag}"
    server = McpServer(slug=f"datos_{tag}", name="Datos", status="activo")
    db.add(server)
    db.flush()
    tool = McpTool(
        server_id=server.id, slug=tool_name, name=tool_name,
        description="consulta registros", governance="read",
    )
    db.add(tool)
    db.add(AgentMcpGrant(agent_id=agent.id, mcp_server_id=server.id, access_level="all"))
    db.flush()
    return tool_name


def test_approval_citing_tool_id_passes(db, monkeypatch):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    tool_name = _grant_query_tool(db, agent, tag)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(tool_name, {"ids": "6674,5319"})]),
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_aprobacion",
                {
                    "key": "veredicto",
                    "titulo": "Perímetro",
                    "contexto": "He revisado los registros 6674 y 5319. Ninguno reservado.",
                },
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    monkeypatch.setattr(
        agent_run_engine,
        "_execute_tool",
        lambda name, args, registry, **kwargs: (
            json.dumps(
                {"ok": True, "filas": [{"id": "6674"}, {"id": "5319"}]},
                ensure_ascii=False,
            ),
            name,
            False,
        ),
    )
    run = create_run(db, agent, user)
    assert run.status == "waiting_approval"
    assert not any("no consta" in (s.title or "") for s in run.steps if s.kind == "error")


def test_invented_id_is_rejected_and_named(db, monkeypatch):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    tool_name = _grant_query_tool(db, agent, tag)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(tool_name, {"ids": "6674"})]),
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_aprobacion",
                {
                    "key": "veredicto",
                    "titulo": "Reservados",
                    "contexto": "2 activos están marcados como reservados (1054885 y 1054888).",
                },
            )]),
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_datos",
                {"peticiones": [{"key": "nota", "prompt": "Sigo sin el dato"}]},
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    monkeypatch.setattr(
        agent_run_engine,
        "_execute_tool",
        lambda name, args, registry, **kwargs: (
            json.dumps({"ok": True, "filas": [{"id": "6674"}]}, ensure_ascii=False),
            name,
            False,
        ),
    )
    run = create_run(db, agent, user)
    assert run.status == "waiting_input"
    errors = [s.title for s in run.steps if s.kind == "error"]
    assert any("1054885" in t for t in errors)
    assert any("no consta" in t for t in errors)


def test_dates_counts_and_ratios_do_not_trip_the_rail(db, monkeypatch):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_aprobacion",
                {
                    "key": "ok",
                    "titulo": "Resumen",
                    "contexto": "Fecha 2026-09-01. Hay 63 activos y 5 de 5 revisados.",
                },
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    run = create_run(db, agent, user)
    assert run.status == "waiting_approval"


def test_real_cycle_invented_ids_on_close(db, monkeypatch):
    """Reproducción: perímetro real en la tool; el cierre cita dos IDs que no salieron."""
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    tool_name = _grant_query_tool(db, agent, tag)
    db.commit()

    real_ids = ["6674", "5319", "6003", "8257", "8982"]
    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(tool_name, {"ids": ",".join(real_ids)})]),
            _FakeMsg(tool_calls=[_FakeToolCall(
                "finalizar_ciclo",
                {
                    "resumen": (
                        "Además, al revisar el bucket, 2 activos están marcados como "
                        "reservados (1054885 y 1054888), por lo que no se puede cerrar."
                    ),
                    "exito": False,
                },
            )]),
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_datos",
                {"peticiones": [{"key": "aclara", "prompt": "Necesito consultar de nuevo"}]},
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    monkeypatch.setattr(
        agent_run_engine,
        "_execute_tool",
        lambda name, args, registry, **kwargs: (
            json.dumps(
                {
                    "ok": True,
                    "filas": [{"id": i, "reservado": False} for i in real_ids],
                },
                ensure_ascii=False,
            ),
            name,
            False,
        ),
    )
    run = create_run(db, agent, user)
    assert run.status != "pending_close"
    errors = " ".join(s.title or "" for s in run.steps if s.kind == "error")
    assert "1054885" in errors
    assert "no consta" in errors


def test_id_from_person_value_is_legitimate(db, monkeypatch):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_datos",
                {"peticiones": [{"key": "excluir", "prompt": "Indica el registro a excluir"}]},
            )]),
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_aprobacion",
                {
                    "key": "vb",
                    "titulo": "Exclusión",
                    "contexto": "Se excluye el registro 8982 aportado por la persona.",
                },
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    run = create_run(db, agent, user)
    from app.services.agent_run_service import provide_inputs

    run = provide_inputs(db, run, user, {"excluir": "8982"})
    assert run.status == "waiting_approval"


def test_id_from_uploaded_file_is_legitimate(db, monkeypatch):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "finalizar_ciclo",
                {"resumen": "Perímetro recibido: 8257 listo.", "exito": False},
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    run = create_run(
        db, agent, user,
        initial_files=[{
            "key": "perimetro",
            "filename": "perimetro.csv",
            "content_type": "text/csv",
            "content": b"id;estado\n8257;ok\n",
        }],
    )
    assert run.status == "pending_close"


def test_id_from_knowledge_is_legitimate(db, monkeypatch):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    area = KnowledgeArea(
        slug=f"ref_{tag}",
        name="Referencia",
        path_prefix=f"ref_{tag}/",
        description="Documentos de referencia",
    )
    db.add(area)
    db.flush()
    db.add(AgentKnowledgeGrant(agent_id=agent.id, area_id=area.id, access_level="read"))
    db.commit()
    get_knowledge_storage().save(
        f"ref_{tag}/criterio.md",
        b"El registro de ejemplo 6003 aparece en la plantilla.",
    )

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_aprobacion",
                {
                    "key": "vb",
                    "titulo": "Criterio",
                    "contexto": "Según el conocimiento, el registro 6003 es el ejemplo.",
                },
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    run = create_run(db, agent, user)
    assert run.status == "waiting_approval"
    evidence = cycle_evidence_tokens(db, run, agent)
    assert "6003" in evidence


def test_solicitar_datos_date_placeholder_does_not_trip_guard(db, monkeypatch):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_datos",
                {"peticiones": [{
                    "key": "fecha_corte",
                    "prompt": "Indica la fecha en formato YYYY-MM-DD o dd/mm/aaaa.",
                }]},
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    run = create_run(db, agent, user)
    assert run.status == "waiting_input"
    assert not any("no consta" in (s.title or "") for s in run.steps if s.kind == "error")


def test_honest_no_consta_on_unknown_token_passes(db, monkeypatch):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "finalizar_ciclo",
                {
                    "resumen": "El identificador 1054885 no consta; no lo afirmo.",
                    "exito": False,
                },
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    run = create_run(db, agent, user)
    assert run.status == "pending_close"
