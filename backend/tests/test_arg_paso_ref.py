"""Argumentos por referencia: el modelo nombra paso y columna; Kiril inyecta valores."""
import json
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import get_password_hash
from app.models.agent import Agent, AgentMcpGrant, AgentMcpToolGrant
from app.models.agent_run import AgentRun
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool
from app.models.user import User
from app.services import agent_run_engine
from app.services.agent_run_engine import add_step, build_run_system_prompt
from app.services.agent_run_service import create_run
from app.services.mcp_artifacts import (
    classify_args_via,
    extract_column_values,
    hydrate_tool_args,
    parse_arg_ref,
    sanitize_trace_args,
    store_tool_result,
    trace_args_fields,
)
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
        self.seen_messages = []

    def __call__(self, messages, **kwargs):
        self.seen_messages.append([dict(m) for m in messages])
        if not self.responses:
            return type("R", (), {"choices": [type("C", (), {"message": _FakeMsg(content="sin guion")})()]})()
        msg = self.responses.pop(0)
        return type("R", (), {"choices": [type("C", (), {"message": msg})()]})()


def _mk_user(db, tag: str) -> User:
    user = User(
        email=f"aref.{tag}@example.com",
        hashed_password=get_password_hash("DemoValid1!"),
        first_name="Aref",
        last_name="Runs",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    return user


def _mk_agent(db, tag: str) -> Agent:
    agent = Agent(
        slug=f"aref_{tag}",
        name="Agente Arg Ref",
        enabled=True,
        mode="reactive",
        mission="Encadenar tools por referencia de columna.",
        routing_users=[],
        checkpoint_config={"type": "autonomous", "approvers": ["isabel"]},
    )
    db.add(agent)
    db.flush()
    return agent


def _run(db) -> AgentRun:
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    run = AgentRun(
        agent_id=agent.id,
        created_by=user.id,
        correlation_id=f"corr-aref-{tag}",
        status="running",
        context={},
    )
    db.add(run)
    db.flush()
    return run


def _store_ok_filas(db, run: AgentRun, seq: int, filas: list, *, tool: str = "listar_origen") -> None:
    step = add_step(
        db, run, "tool_call", tool,
        detail={"ok": True, "tool": tool, "total": len(filas)},
    )
    if step.seq != seq:
        step.seq = seq
        db.flush()
    content = json.dumps({
        "ok": True,
        "server": "origen",
        "tool": tool,
        "data": {"ok": True, "filas": filas, "total": len(filas)},
    }, ensure_ascii=False)
    store_tool_result(run, seq, content)


def test_parse_arg_ref_accepts_object_and_json_string():
    assert parse_arg_ref({"desde": "paso:19", "columna": "COL_ID"}) == {
        "desde": "paso:19", "columna": "COL_ID",
    }
    assert parse_arg_ref('{"desde":"paso:3","columna":"X"}') == {
        "desde": "paso:3", "columna": "X",
    }
    assert parse_arg_ref("A-001,A-002") is None
    assert parse_arg_ref({"desde": "paso:1"}) == "la referencia no tiene «columna»"
    assert parse_arg_ref({"hoja": "Datos", "desde": "paso:7"}) == "la referencia no tiene «columna»"


def test_extract_column_values_skips_blanks():
    filas = [
        {"COL_ID": "A-001", "OTRA": "x"},
        {"COL_ID": "", "OTRA": "y"},
        {"COL_ID": "A-003", "OTRA": "z"},
    ]
    assert extract_column_values(filas, "COL_ID") == ["A-001", "A-003"]


def test_hydrate_arg_ref_injects_comma_list(db):
    run = _run(db)
    filas = [{"COL_ID": f"A-{i:03d}", "NOTA": "ok"} for i in range(1, 6)]
    _store_ok_filas(db, run, 19, filas)
    db.flush()

    original = {"ids": {"desde": "paso:19", "columna": "COL_ID"}}
    args, err = hydrate_tool_args(db, run, original)
    assert err is None
    assert args["ids"] == "A-001,A-002,A-003,A-004,A-005"
    assert original["ids"] == {
        "desde": "paso:19", "columna": "COL_ID", "valores": 5, "via": "referencia",
    }
    traced = sanitize_trace_args(original)
    dumped = json.dumps(traced)
    assert traced["ids"]["valores"] == 5
    assert traced["ids"]["via"] == "referencia"
    assert "A-001" not in dumped
    assert "A-005" not in dumped


def test_hydrate_arg_ref_63_rows(db):
    run = _run(db)
    ids = [f"ID-{6000 + i}" for i in range(63)]
    _store_ok_filas(db, run, 8, [{"COL_ID": i, "EXTRA": "x"} for i in ids])
    db.flush()

    original = {"clave": {"desde": "paso:8", "columna": "COL_ID"}}
    args, err = hydrate_tool_args(db, run, original)
    assert err is None
    assert args["clave"] == ",".join(ids)
    assert original["clave"]["valores"] == 63
    assert "ID-6000" not in json.dumps(original)


def test_hydrate_arg_ref_missing_step(db):
    run = _run(db)
    _args, err = hydrate_tool_args(db, run, {
        "ids": {"desde": "paso:99", "columna": "COL_ID"},
    })
    assert err == "no existe el paso 99 en este ciclo"


def test_hydrate_arg_ref_failed_step(db):
    run = _run(db)
    add_step(db, run, "tool_call", "tool fallida: listar_origen", detail={
        "ok": False, "tool": "listar_origen", "error": "timeout origen",
    })
    step = run.steps[-1]
    store_tool_result(run, step.seq, json.dumps({
        "ok": True,
        "data": {"ok": False, "error": "timeout origen", "filas": []},
    }))
    db.flush()
    _args, err = hydrate_tool_args(db, run, {
        "ids": {"desde": f"paso:{step.seq}", "columna": "COL_ID"},
    })
    assert err and f"paso {step.seq} falló" in err
    assert "timeout origen" in err


def test_hydrate_arg_ref_missing_column(db):
    run = _run(db)
    _store_ok_filas(db, run, 4, [{"COL_ID": "A-1"}])
    db.flush()
    _args, err = hydrate_tool_args(db, run, {
        "ids": {"desde": "paso:4", "columna": "NO_EXISTE"},
    })
    assert err and "paso 4" in err
    assert "NO_EXISTE" in err
    assert "columnas disponibles:" in err
    assert "COL_ID" in err


def test_hydrate_arg_ref_anexo1_hint(db):
    run = _run(db)
    _store_ok_filas(db, run, 7, [
        ["Particularidades", None, None],
        ["ID_ACTIVO_SAREB", "DES_SERVICER_COMERCIAL", "ESTRATEGIA"],
    ])
    db.flush()
    _args, err = hydrate_tool_args(db, run, {
        "ids_sareb": {"desde": "paso:7", "columna": "ID_ACTIVO_SAREB"},
    })
    assert err and "paso 7" in err
    assert "ID_ACTIVO_SAREB" in err
    assert "Particularidades" in err
    assert "A5" in err


def test_hydrate_normalizes_excel_hoja_int(db):
    run = _run(db)
    args, err = hydrate_tool_args(db, run, {"hoja": 0, "desde": "A1"})
    assert err is None
    assert args["hoja"] == 0


def test_hydrate_arg_ref_empty_column_is_error(db):
    run = _run(db)
    _store_ok_filas(db, run, 2, [{"COL_ID": "", "OTRA": "x"}])
    db.flush()
    _args, err = hydrate_tool_args(db, run, {
        "ids": {"desde": "paso:2", "columna": "COL_ID"},
    })
    assert err == "el paso 2 no tiene valores en la columna COL_ID"


def test_classify_args_via_marks_ref_and_literal():
    via = classify_args_via({
        "ids": {"desde": "paso:3", "columna": "COL_ID", "valores": 5, "via": "referencia"},
        "nombre": "trabajo.xlsx",
        "hojas_ref": [{"hoja": "Datos", "desde": "paso:3"}],
        "file_id": "f-1",
        "hojas_payload": "oculto",
    })
    assert via["ids"] == "referencia"
    assert via["nombre"] == "literal"
    assert via["hojas_ref"] == "referencia"
    assert via["file_id"] == "referencia"
    assert "hojas_payload" not in via
    fields = trace_args_fields({
        "ids": {"desde": "paso:3", "columna": "COL_ID"},
        "clave": "AA-000-042-895-155",
    })
    assert fields["args_via"]["ids"] == "referencia"
    assert fields["args_via"]["clave"] == "literal"


def test_hydrate_keeps_literal_alongside_ref(db):
    run = _run(db)
    _store_ok_filas(db, run, 1, [{"COL_ID": "A-1"}])
    db.flush()
    args, err = hydrate_tool_args(db, run, {"ids": "A-9,A-8"})
    assert err is None
    assert args["ids"] == "A-9,A-8"


def test_run_prompt_teaches_arg_ref_without_domain_names(db):
    run = _run(db)
    agent = db.query(Agent).filter(Agent.id == run.agent_id).one()
    prompt = build_run_system_prompt(db, agent, run)
    assert "ARGUMENTOS POR REFERENCIA" in prompt
    assert '"desde":"paso:N"' in prompt
    assert "columna" in prompt
    assert "evidencia" in prompt
    assert "SAREB" not in prompt
    assert "VAyS" not in prompt
    assert "CODIGO_INMUEBLE" not in prompt


def test_execute_tool_sends_resolved_values_not_the_ref(db, monkeypatch):
    from app.services import agent_chat_engine
    from app.services.agent_chat_engine import _execute_tool

    run = _run(db)
    _store_ok_filas(db, run, 19, [{"COL_ID": "A-001"}, {"COL_ID": "A-002"}])
    db.flush()

    tag = uuid4().hex[:8]
    server = McpServer(slug=f"origen_exec_{tag}", name="Origen", status="activo")
    db.add(server)
    db.flush()
    tool = McpTool(
        server_id=server.id, slug=f"detalle_{tag}", name="consultar_detalle",
        description="detalle", governance="read",
        input_schema={
            "type": "object",
            "properties": {"ids": {"type": "string"}},
            "required": ["ids"],
        },
    )
    db.add(tool)
    db.commit()
    db.refresh(server)

    seen: dict = {}

    def capture(_server, name, args):
        seen["name"] = name
        seen["args"] = dict(args)
        return {"ok": True, "data": {"ok": True, "filas": [], "total": 0}}

    monkeypatch.setattr(agent_chat_engine, "call_mcp_tool", capture)
    monkeypatch.setattr(settings, "MCP_LIVE_ENABLED", True)
    original = {"ids": {"desde": "paso:19", "columna": "COL_ID"}}
    content, _label, denied = _execute_tool(
        "consultar_detalle", original, {"consultar_detalle": server}, db=db, run=run,
    )
    assert denied is False
    payload = json.loads(content)
    assert payload["ok"] is True
    assert seen["args"]["ids"] == "A-001,A-002"
    assert original["ids"]["valores"] == 2
    assert "A-001" not in json.dumps(original)


def test_cycle_chains_63_rows_without_model_writing_values(db, monkeypatch):
    """63 filas: el modelo nombra la columna del paso; Kiril inyecta. Traza sin valores."""
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    server = McpServer(slug=f"origen_aref_{tag}", name="Origen", status="activo")
    db.add(server)
    db.flush()
    tools = []
    for name in ("listar_origen", "consultar_detalle"):
        tool = McpTool(
            server_id=server.id, slug=f"{name}_{tag}", name=name,
            description=name, governance="read",
        )
        db.add(tool)
        tools.append(tool)
    db.flush()
    db.add(AgentMcpGrant(agent_id=agent.id, mcp_server_id=server.id, access_level="custom"))
    for tool in tools:
        db.add(AgentMcpToolGrant(agent_id=agent.id, mcp_tool_id=tool.id))
    db.commit()

    ids = [f"ID-{6000 + i}" for i in range(63)]
    captured: list[dict] = []

    def fake_exec(name, args, registry, **kwargs):
        if name == "consultar_detalle":
            from app.services.mcp_artifacts import hydrate_tool_args as hydrate

            hydrated, err = hydrate(kwargs["db"], kwargs["run"], args)
            if err:
                return json.dumps({"ok": False, "error": err}, ensure_ascii=False), name, False
            captured.append(hydrated)
            return json.dumps({
                "ok": True,
                "server": server.slug,
                "tool": name,
                "data": {"ok": True, "filas": [{"COL_ID": v} for v in hydrated["ids"].split(",")], "total": 63},
            }, ensure_ascii=False), name, False
        return json.dumps({
            "ok": True,
            "server": "origen",
            "tool": name,
            "data": {"ok": True, "filas": [{"COL_ID": i, "EXTRA": "x"} for i in ids], "total": 63},
        }, ensure_ascii=False), name, False

    monkeypatch.setattr(agent_run_engine, "_execute_tool", fake_exec)
    monkeypatch.setattr(
        agent_run_engine,
        "_chat_completion_with_retry",
        FakeLLM([
            _FakeMsg(tool_calls=[_FakeToolCall("listar_origen", {})]),
            _FakeMsg(tool_calls=[
                _FakeToolCall("consultar_detalle", {
                    "ids": {"desde": "paso:3", "columna": "COL_ID"},
                }),
                _FakeToolCall("finalizar_ciclo", {"resumen": "encadenado", "exito": True}),
            ]),
        ]),
    )

    run = create_run(db, agent, user)
    assert run.status == "pending_close"
    assert captured
    assert captured[0]["ids"] == ",".join(ids)
    assert captured[0]["ids"].count(",") == 62

    detail_steps = [s for s in run.steps if (s.detail or {}).get("tool") == "consultar_detalle"]
    assert len(detail_steps) == 1
    dumped = json.dumps(detail_steps[0].detail)
    assert "ID-6000" not in dumped
    assert "ID-6062" not in dumped
    args = detail_steps[0].detail.get("args") or {}
    assert args["ids"]["desde"] == "paso:3"
    assert args["ids"]["columna"] == "COL_ID"
    assert args["ids"]["valores"] == 63
    assert args["ids"]["via"] == "referencia"
    via = detail_steps[0].detail.get("args_via") or {}
    assert via["ids"] == "referencia"
    from app.services.citation_guard import extract_tokens

    for key, kind in via.items():
        if kind != "literal":
            continue
        assert not extract_tokens((args or {}).get(key)), f"{key} es identificador literal"
