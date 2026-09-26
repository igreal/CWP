"""Briefing de reanudación: hitos, columnas de paso, fase por claves y orden de skills."""
from __future__ import annotations

import json
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import get_password_hash
from app.models.agent import Agent
from app.models.agent_run import AgentRun
from app.models.skill import Skill
from app.models.user import User
from app.services.agent_run_engine import _event_message, add_step, build_run_system_prompt
from app.services.llm.agent_system_prompt import build_agent_system_prompt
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


def _mk_user(db: Session, tag: str) -> User:
    user = User(
        email=f"brief.{tag}@example.com",
        hashed_password=get_password_hash("DemoValid1!"),
        first_name="Brief",
        last_name="Runs",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    return user


def _mk_agent_with_skills(db: Session, tag: str) -> Agent:
    agent = Agent(
        slug=f"brief_{tag}",
        name="Agente Briefing",
        enabled=True,
        mode="reactive",
        mission="Ciclo de ensayo con tres tramos.",
        routing_users=[],
        checkpoint_config={
            "type": "autonomous",
            "approvers": ["isabel"],
            "tool_preconditions": {
                "fs_depositar": ["reservados_ok", "fecha_confirmada"],
            },
        },
    )
    db.add(agent)
    db.flush()
    sk3 = Skill(slug=f"vays_sk3_tubo_{tag}", name="Tubo y depósito", status="publicado")
    sk1 = Skill(
        slug=f"sk1_entrada_{tag}",
        name="Entrada y Excel",
        status="publicado",
        done_when={"product_ext": [".xlsx", ".xls", ".xlsm"]},
    )
    sk2 = Skill(
        slug=f"vays_sk2_paradas_{tag}",
        name="Paradas de negocio",
        status="publicado",
        done_when={"context_keys": ["reservados_ok", "fecha_confirmada"]},
    )
    db.add_all([sk3, sk1, sk2])
    db.flush()
    agent.skills = [sk3, sk1, sk2]
    db.flush()
    return agent


def _store_ok_filas(db: Session, run: AgentRun, seq: int, filas: list, *, tool: str) -> None:
    step = add_step(db, run, "tool_call", tool, detail={"ok": True, "tool": tool})
    if step.seq != seq:
        step.seq = seq
        db.flush()
    store_tool_result(run, seq, json.dumps({
        "ok": True,
        "tool": tool,
        "data": {"ok": True, "filas": filas, "total": len(filas)},
    }, ensure_ascii=False))


def test_briefing_lists_hitos_keys_columns_and_phase(db):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent_with_skills(db, tag)
    run = AgentRun(
        agent_id=agent.id,
        created_by=user.id,
        correlation_id=f"corr-brief-{tag}",
        status="running",
        context={
            "excel_trabajo_vays": {
                "nombre": "excel_trabajo_vays.xlsx",
                "file_id": "f-1",
                "kind": "producto",
            },
            "reservados_ok": {"veredicto": "ok"},
        },
    )
    db.add(run)
    db.flush()
    add_step(db, run, "hito", "excel_trabajo_listo")
    _store_ok_filas(
        db, run, 13,
        [{"ID_SAREB": "6674", "COD_INMUEBLE_COMPLETO": "CH-6674", "RESERVADO": "NO"}],
        tool="query_bucket_vays",
    )
    db.flush()

    prompt = build_run_system_prompt(db, agent, run)
    assert "BRIEFING DE REANUDACIÓN" in prompt
    assert "excel_trabajo_listo" in prompt
    assert "excel_trabajo_vays" in prompt
    assert "reservados_ok" in prompt
    assert "fecha_confirmada" in prompt
    assert "paso:13" in prompt
    assert "query_bucket_vays" in prompt
    assert "ID_SAREB" in prompt
    assert "SK1 hecha. Ejecuta SK2" in prompt
    assert "PASOS PREVIOS DEL CICLO" not in prompt

    event = _event_message({"type": "approval", "key": "reservados_ok"}, db, agent, run)
    assert event.strip() != "Continúa el proceso."
    assert "SK1 hecha. Ejecuta SK2." in event
    assert "No relistes knowledge" in event
    assert "paso:13 sigue válido" in event


def test_briefing_pins_tabular_step_beyond_recent_cap(db):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent_with_skills(db, tag)
    run = AgentRun(
        agent_id=agent.id,
        created_by=user.id,
        correlation_id=f"corr-pin-{tag}",
        status="running",
        context={
            "excel_trabajo_vays": {
                "nombre": "excel_trabajo_vays.xlsx",
                "file_id": "f-1",
                "kind": "producto",
            },
            "reservados_ok": {"veredicto": "ok"},
            "fecha_confirmada": {"datos": "01/10/2026"},
        },
    )
    db.add(run)
    db.flush()
    _store_ok_filas(
        db, run, 12,
        [{"ID_SAREB": "351568", "CD_PROMOCION_PRNX": 9436, "RESERVADO": "Falso"}],
        tool="query_bucket_vays",
    )
    for _ in range(20):
        add_step(
            db, run, "tool_call", "leer_conocimiento",
            detail={"ok": True, "tool": "leer_conocimiento"},
        )
    db.flush()

    prompt = build_run_system_prompt(db, agent, run)
    assert "paso:12" in prompt
    assert "query_bucket_vays" in prompt
    assert "CD_PROMOCION_PRNX" in prompt
    assert "SK2 hecha. Ejecuta SK3" in prompt

    event = _event_message({"type": "approval", "key": "fecha_confirmada"}, db, agent, run)
    assert "paso:12" in event


def test_system_prompt_lists_skills_in_sk_order(db):
    tag = uuid4().hex[:8]
    agent = _mk_agent_with_skills(db, tag)
    prompt = build_agent_system_prompt(agent, None, None)
    pos1 = prompt.index("Entrada y Excel")
    pos2 = prompt.index("Paradas de negocio")
    pos3 = prompt.index("Tubo y depósito")
    assert pos1 < pos2 < pos3


def test_finish_blocked_when_excel_exists_and_gates_pending(db):
    from app.services.agent_run_engine import finish_blocked_by_phase

    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent_with_skills(db, tag)
    run = AgentRun(
        agent_id=agent.id,
        created_by=user.id,
        correlation_id=f"corr-finish-{tag}",
        status="running",
        context={
            "excel_trabajo_vays": {
                "nombre": "excel_trabajo_vays.xlsx",
                "file_id": "f-1",
                "kind": "producto",
            },
        },
    )
    db.add(run)
    db.flush()
    err = finish_blocked_by_phase(db, run, agent)
    assert err is not None
    assert "solicitar_aprobacion" in err
    assert "fecha_confirmada" in err or "reservados_ok" in err


def test_finish_allowed_with_skills_without_done_when(db):
    from app.services.agent_run_engine import finish_blocked_by_phase

    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = Agent(
        slug=f"plain_sk_{tag}",
        name="Agente con skills sueltas",
        enabled=True,
        mode="reactive",
        mission="Sin done_when.",
        routing_users=[],
        checkpoint_config={"type": "autonomous", "approvers": ["isabel"]},
    )
    db.add(agent)
    db.flush()
    skills = [
        Skill(slug=f"sk1_a_{tag}", name="Uno", status="publicado"),
        Skill(slug=f"sk2_b_{tag}", name="Dos", status="publicado"),
    ]
    db.add_all(skills)
    db.flush()
    agent.skills = skills
    db.flush()
    run = AgentRun(
        agent_id=agent.id,
        created_by=user.id,
        correlation_id=f"corr-nodone-{tag}",
        status="running",
        context={},
    )
    db.add(run)
    db.flush()
    assert finish_blocked_by_phase(db, run, agent) is None


def test_finish_allowed_without_skills_or_excel(db):
    from app.services.agent_run_engine import finish_blocked_by_phase

    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = Agent(
        slug=f"plain_{tag}",
        name="Agente plano",
        enabled=True,
        mode="reactive",
        mission="Sin skills.",
        routing_users=[],
        checkpoint_config={"type": "autonomous", "approvers": ["isabel"]},
    )
    db.add(agent)
    db.flush()
    run = AgentRun(
        agent_id=agent.id,
        created_by=user.id,
        correlation_id=f"corr-plain-{tag}",
        status="running",
        context={},
    )
    db.add(run)
    db.flush()
    assert finish_blocked_by_phase(db, run, agent) is None


def test_finish_blocked_before_excel_when_next_skill(db):
    from app.services.agent_run_engine import finish_blocked_by_phase

    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent_with_skills(db, tag)
    run = AgentRun(
        agent_id=agent.id,
        created_by=user.id,
        correlation_id=f"corr-preexcel-{tag}",
        status="running",
        context={},
    )
    db.add(run)
    db.flush()
    err = finish_blocked_by_phase(db, run, agent)
    assert err is not None
    assert "artefacto" in err


def _mk_run_with_failed_tool(db: Session, tag: str):
    """Escenario del interbloqueo: SK1 sin artefacto, gates de SK2 pendientes, tool fallida."""
    user = _mk_user(db, tag)
    agent = _mk_agent_with_skills(db, tag)
    run = AgentRun(
        agent_id=agent.id,
        created_by=user.id,
        correlation_id=f"corr-failtool-{tag}",
        status="running",
        context={},
    )
    db.add(run)
    db.flush()
    add_step(db, run, "tool_call", "excel_escribir", detail={"ok": False, "tool": "excel_escribir"})
    db.flush()
    return run, agent


def test_failure_close_allowed_after_failed_tool(db):
    """Cierre con exito=false tras una tool fallida: la fase pendiente no lo bloquea."""
    from app.services.agent_run_engine import finish_blocked_by_phase

    run, agent = _mk_run_with_failed_tool(db, uuid4().hex[:8])
    assert finish_blocked_by_phase(db, run, agent, exito=False) is None


def test_success_close_after_failed_tool_names_artifact_not_gates(db):
    """Con tool fallida y artefacto pendiente, el bloqueo no atribuye a la fase
    actual las claves de parada de otras fases ni manda a solicitar_datos."""
    from app.services.agent_run_engine import finish_blocked_by_phase

    run, agent = _mk_run_with_failed_tool(db, uuid4().hex[:8])
    err = finish_blocked_by_phase(db, run, agent, exito=True)
    assert err is not None
    assert "artefacto" in err
    assert "exito=false" in err
    assert "fecha_confirmada" not in err
    assert "reservados_ok" not in err
    assert "solicitar_datos" not in err
