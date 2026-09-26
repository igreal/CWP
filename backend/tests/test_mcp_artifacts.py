"""Puente MCP ↔ run_files: hidratar file_id y registrar artefactos sin binario al modelo."""
import base64
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import get_password_hash
from app.models.agent import Agent
from app.models.agent_run import AgentRun
from app.models.conversation import ConversationSession
from app.models.user import User
from app.services.conversation_file_service import (
    get_conversation_file,
    save_conversation_file,
)
from app.services.mcp_artifacts import hydrate_tool_args, ingest_mcp_result, sanitize_mcp_result
from app.services.run_file_service import get_run_file, save_run_file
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


def _run(db: Session):
    tag = uuid4().hex[:8]
    user = User(
        email=f"art_{tag}@t.local",
        hashed_password=get_password_hash("DemoValid1!"),
        first_name="Art",
        last_name="Facts",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    agent = Agent(slug=f"ag_{tag}", name="Ag", enabled=True, mode="reactive", routing_users=[])
    db.add(agent)
    db.flush()
    run = AgentRun(
        agent_id=agent.id,
        created_by=user.id,
        correlation_id=f"corr-{tag}",
        status="running",
        context={},
    )
    db.add(run)
    db.flush()
    return run, agent


def test_hydrate_file_id_adds_content_base64(db):
    run, _agent = _run(db)
    rf = save_run_file(
        db, run, filename="p.xlsx", content=b"excel-bytes",
        kind="aportacion", origin="persona", context_key="perimetro",
    )
    args, err = hydrate_tool_args(db, run, {"file_id": rf.id, "max_filas": 10})
    assert err is None
    assert args["content_base64"]
    assert args["nombre"] == "p.xlsx"


def test_hydrate_unknown_file_id(db):
    run, _agent = _run(db)
    _args, err = hydrate_tool_args(db, run, {"file_id": str(uuid4())})
    assert err and "no existe" in err


def test_hydrate_plantilla_file_id_adds_plantilla_base64(db):
    run, _agent = _run(db)
    rf = save_run_file(
        db, run, filename="plantilla.xlsx", content=b"plantilla-bytes",
        kind="aportacion", origin="agente", context_key="plantilla_tubo",
    )
    args, err = hydrate_tool_args(db, run, {"plantilla_file_id": rf.id, "nombre": "salida.xlsx"})
    assert err is None
    assert args["plantilla_base64"] == base64.b64encode(b"plantilla-bytes").decode("ascii")
    assert args["nombre"] == "salida.xlsx"
    assert "content_base64" not in args


def test_hydrate_plantilla_file_id_unknown(db):
    run, _agent = _run(db)
    _args, err = hydrate_tool_args(db, run, {"plantilla_file_id": str(uuid4())})
    assert err and "no existe" in err


def test_ingest_registers_xlsx_and_strips_binary(db):
    run, agent = _run(db)
    result = {
        "ok": True,
        "server": "utils",
        "tool": "excel_escribir",
        "data": {
            "ok": True,
            "_kiril_artifact": {
                "filename": "tubo.xlsx",
                "content_base64": "UEsA",  # PK-ish stub; decode of "PK\x00"
                "kind": "producto",
                "context_key": "tubo",
                "custodiar": True,
                "content_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            },
        },
    }
    # Valid base64 of b"PK"
    import base64

    result["data"]["_kiril_artifact"]["content_base64"] = base64.b64encode(b"PK-xlsx").decode("ascii")
    out = ingest_mcp_result(db, run, agent, result)
    ref = out["data"]["fichero"]
    assert ref["nombre"] == "tubo.xlsx"
    assert "_kiril_artifact" not in out["data"]
    rf = get_run_file(db, run, ref["file_id"])
    assert rf is not None and rf.origin == "agente"
    assert run.context["tubo"]["file_id"] == rf.id


def test_sanitize_drops_reserved_keys():
    clean = sanitize_mcp_result({
        "ok": True,
        "data": {"hola": 1, "_kiril_artifact": {"content_base64": "xx"}, "content_base64": "yy"},
    })
    assert clean["data"] == {"hola": 1}


def test_ingest_metadata_only_package(db):
    run, agent = _run(db)
    result = {
        "ok": True,
        "data": {
            "_kiril_artifact": {
                "filename": "paquete.zip",
                "kind": "evidencia",
                "custodiar": False,
                "sha256": "a" * 64,
                "size_bytes": 12,
                "context_key": "paquete",
            }
        },
    }
    out = ingest_mcp_result(db, run, agent, result)
    ref = out["data"]["fichero"]
    rf = get_run_file(db, run, ref["file_id"])
    assert rf is not None
    assert rf.storage_ref is None
    assert rf.sha256 == "a" * 64


def test_hydrate_conversation_file_id(db):
    tag = uuid4().hex[:8]
    user = User(
        email=f"chat_{tag}@t.local",
        hashed_password=get_password_hash("DemoValid1!"),
        first_name="Chat",
        last_name="File",
        is_active=True,
        is_verified=True,
    )
    agent = Agent(slug=f"ag_chat_{tag}", name="Ag", enabled=True, mode="reactive", routing_users=[])
    db.add_all([user, agent])
    db.flush()
    session = ConversationSession(
        correlation_id=f"corr-chat-{tag}",
        user_id=user.id,
        agent_id=agent.id,
        status="running",
    )
    db.add(session)
    db.flush()
    cf = save_conversation_file(
        db, session, filename="cartera.xlsx", content=b"xlsx-bytes", origin="persona", uploaded_by=user.id
    )
    args, err = hydrate_tool_args(db, session, {"file_id": cf.id})
    assert err is None
    assert args["content_base64"]
    assert args["nombre"] == "cartera.xlsx"
    stored = get_conversation_file(db, session, cf.id)
    assert stored is not None
