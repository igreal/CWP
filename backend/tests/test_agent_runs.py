"""Motor de ejecución de ciclos: recorrido completo con LLM falso, lease y estados."""
import json
import time
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.core.security import get_password_hash
from app.models.agent import Agent, AgentMcpGrant, AgentMcpToolGrant
from app.models.agent_run import AgentRun, AgentRunApproval, AgentRunStep
from app.models.audit_event import AuditEvent
from app.models.inbox_item import InboxItem
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool
from app.models.skill import Skill
from app.models.user import User
from app.core.config import settings
from app.services import agent_chat_engine, agent_run_engine
from app.services.agent_run_engine import RunStateError, acquire_lease, release_lease
from app.services.agent_run_service import (
    abort_run,
    confirm_close,
    create_run,
    iter_resolve_approval,
    iter_provide_inputs,
    provide_inputs,
    resolve_approval,
    retry_run,
    wake_due_runs,
)


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture
def db() -> Session:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture(autouse=True)
def _ignore_ajustes_overlay(monkeypatch):
    monkeypatch.setattr(
        "app.services.platform_runtime_settings._cached_overrides",
        lambda db=None: {},
    )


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


class _FakeChoice:
    def __init__(self, msg):
        self.message = msg


class _FakeResponse:
    def __init__(self, msg):
        self.choices = [_FakeChoice(msg)]


class FakeLLM:
    """Cola de respuestas + captura de los mensajes que recibe el modelo."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.seen_messages = []

    def __call__(self, messages, **kwargs):
        self.seen_messages.append([dict(m) for m in messages])
        if not self.responses:
            return _FakeResponse(_FakeMsg(content="sin guion"))
        return _FakeResponse(self.responses.pop(0))


def _mk_user(db, tag: str, prefix: str) -> User:
    user = User(
        email=f"{prefix}.run.{tag}@example.com",
        hashed_password=get_password_hash("DemoValid1!"),
        first_name=prefix.capitalize(),
        last_name="Runs",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    return user


def _grant_write_tool(db, agent: Agent, server: McpServer, tool: McpTool) -> None:
    """B4: la escritura exige concesión tool a tool; «all» no la cubre."""
    db.add(AgentMcpGrant(agent_id=agent.id, mcp_server_id=server.id, access_level="custom"))
    db.add(AgentMcpToolGrant(agent_id=agent.id, mcp_tool_id=tool.id))


def _mk_agent(db, tag: str, **checkpoint_extra) -> Agent:
    agent = Agent(
        slug=f"ciclo_test_{tag}",
        name="Agente Ciclo Test",
        enabled=True,
        mode="reactive",
        mission="Ejecutar el proceso de ensayo de tres etapas.",
        routing_users=[],
        checkpoint_config={"type": "autonomous", "approvers": ["isabel"], **checkpoint_extra},
    )
    db.add(agent)
    db.flush()
    return agent


def test_agent_without_autonomous_config_cannot_run(db):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag, "carlos")
    agent = Agent(slug=f"chat_only_{tag}", name="Solo chat", enabled=True, mode="chat", routing_users=[])
    db.add(agent)
    db.commit()
    with pytest.raises(RunStateError):
        create_run(db, agent, user)


def test_full_cycle_input_approval_sleep_complete(db, monkeypatch):
    """Criterios 1-5 y 7-8 del encargo, con LLM falso: el payload de la aprobación viaja."""
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    isabel = _mk_user(db, tag, "isabel")
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM(
        [
            # Avance 1 (start): falta el dato de entrada → lo pide, no arranca a ciegas.
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_datos",
                {"peticiones": [{"key": "fecha_ciclo", "prompt": "Confirma la fecha; te propongo el día 1"}]},
            )]),
            # Avance 2 (input aportado): ejecuta y se detiene en la aprobación.
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_aprobacion",
                {
                    "key": "exclusiones",
                    "titulo": "Activos reservados",
                    "contexto": "Revisa los activos reservados y aporta la lista a excluir.",
                },
            )]),
            # Avance 3 (aprobación OK): se asigna una espera.
            _FakeMsg(tool_calls=[_FakeToolCall(
                "programar_espera",
                {"horas": 1 / 3600, "motivo": "réplica nocturna"},
            )]),
            # Avance 4 (espera vencida): finaliza usando el dato aprobado.
            _FakeMsg(tool_calls=[_FakeToolCall(
                "finalizar_ciclo",
                {"resumen": "Fichero generado sin los activos excluidos", "exito": True,
                 "resultado": {"filas_excluidas": 2}},
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    # 1 · Lanzar sin el dato: no arranca, dice qué falta y a quién.
    run = create_run(db, agent, creator, message="ciclo mensual")
    assert run.status == "waiting_input"
    assert run.waiting_on["requests"][0]["key"] == "fecha_ciclo"
    assert run.waiting_on["requests"][0]["to"] == ["carlos"]
    input_items = db.query(InboxItem).filter(InboxItem.run_id == run.id, InboxItem.item_type == "input").all()
    assert len(input_items) == 1 and not input_items[0].resolved

    # 2 · Aportar el dato: corre y se detiene en la aprobación.
    run = provide_inputs(db, run, creator, {"fecha_ciclo": "2026-09-01"})
    assert run.status == "waiting_approval"
    assert run.context["fecha_ciclo"] == "2026-09-01"
    approval = db.query(AgentRunApproval).filter(AgentRunApproval.run_id == run.id).one()
    assert approval.status == "pending"
    assert approval.requested_to == ["isabel"]

    # 3 · La parada está en la bandeja de la persona indicada, con contexto.
    approval_item = (
        db.query(InboxItem)
        .filter(InboxItem.run_id == run.id, InboxItem.item_type == "approval")
        .one()
    )
    assert "isabel" in approval_item.routing_users
    assert "reservados" in (approval_item.description or "")

    # 7 · Reinicio del backend: el estado está en BD, otra sesión lo retoma tal cual.
    fresh = SessionLocal()
    try:
        reloaded = fresh.query(AgentRun).filter(AgentRun.id == run.id).one()
        assert reloaded.status == "waiting_approval"
        assert reloaded.lock_owner is None  # sin lease colgado
    finally:
        fresh.close()

    # 4 · OK + dato (la lista de exclusiones).
    payload = {"excluir": ["A-001", "A-002"]}
    run = resolve_approval(db, run, approval, isabel, verdict="ok", payload=payload)
    assert run.status == "sleeping"
    assert run.wake_at is not None
    assert run.context["exclusiones"]["datos"] == payload

    # 5 · El dato llega a los avances posteriores: está en el prompt del avance tras la aprobación.
    system_after_approval = fake.seen_messages[-1][0]["content"]
    assert "A-001" in system_after_approval and "A-002" in system_after_approval

    # Espera vencida → el barrido del ticker la reanuda; el agente PROPONE el
    # cierre (no cierra él): queda pendiente de una persona o del plazo.
    time.sleep(1.2)
    wake_due_runs(db, limit=500)
    db.expire_all()
    run = db.query(AgentRun).filter(AgentRun.id == run.id).one()
    assert run.status == "pending_close"
    assert run.result == {"filas_excluidas": 2}
    assert run.summary.startswith("Fichero generado")
    assert run.wake_at is not None  # vencimiento del auto-cierre
    assert run.finished_at is None
    close_items = db.query(InboxItem).filter(InboxItem.run_id == run.id, InboxItem.item_type == "close").all()
    assert len(close_items) == 1 and not close_items[0].resolved

    # El prompt del último avance también lleva el payload (viaja por BD, no por memoria).
    system_final = fake.seen_messages[-1][0]["content"]
    assert "A-001" in system_final

    # La persona confirma el cierre propuesto.
    run = confirm_close(db, run, creator)
    assert run.status == "completed"
    assert run.finished_at is not None

    # 8 · Toda la ejecución es reconstruible por correlación en la auditoría.
    actions = {
        e.action
        for e in db.query(AuditEvent).filter(AuditEvent.correlation_id == run.correlation_id).all()
    }
    assert {"lanzó ciclo", "ciclo · pide datos", "aportó datos al ciclo", "ciclo · pide aprobación",
            "aprobó parada", "ciclo · espera programada", "ciclo · cierre propuesto",
            "ciclo · completado"} <= actions

    # Bandeja limpia al terminar.
    pending = db.query(InboxItem).filter(InboxItem.run_id == run.id, InboxItem.resolved == False).count()
    assert pending == 0


def test_rejected_approval_escalates_and_retry_resumes(db, monkeypatch):
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    isabel = _mk_user(db, tag, "isabel")
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_aprobacion",
                {"key": "visto_bueno", "titulo": "Paquete documental", "contexto": "Revisa el paquete."},
            )]),
            # Respuesta al retry tras el escalado.
            _FakeMsg(tool_calls=[_FakeToolCall(
                "finalizar_ciclo", {"resumen": "Cerrado tras revisión", "exito": False},
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, creator)
    assert run.status == "waiting_approval"
    approval = db.query(AgentRunApproval).filter(AgentRunApproval.run_id == run.id).one()

    # 6 · NO OK: el ciclo se detiene y queda escalado; no se avanza "por si acaso".
    run = resolve_approval(db, run, approval, isabel, verdict="no_ok", comment="faltan documentos")
    assert run.status == "escalated"
    assert "rechazada" in run.waiting_on["reason"]
    assert len(fake.responses) == 1  # el LLM no fue llamado tras el rechazo

    run = retry_run(db, run, creator)
    assert run.status == "pending_close"  # el agente propone el cierre; cierra la persona o el plazo


def test_iter_resolve_approval_emits_live_progress(db, monkeypatch):
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "ana")
    isabel = _mk_user(db, tag, "isabel")
    agent_reject = _mk_agent(db, f"{tag}r")
    agent_ok = _mk_agent(db, f"{tag}o")
    db.commit()

    fake_reject = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_aprobacion",
                {"key": "visto_bueno", "titulo": "Paquete", "contexto": "Revisa."},
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake_reject)
    run_reject = create_run(db, agent_reject, creator)
    approval_reject = db.query(AgentRunApproval).filter(AgentRunApproval.run_id == run_reject.id).one()
    rejected = list(
        iter_resolve_approval(db, run_reject, approval_reject, isabel, verdict="no_ok", comment="no")
    )
    assert rejected[0][0] == "human_event"
    assert "rechazó" in rejected[0][1]["title"]
    assert rejected[-1][0] == "result"
    assert all(kind != "llm_start" for kind, _ in rejected)

    fake_ok = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_aprobacion",
                {"key": "visto_bueno", "titulo": "Paquete", "contexto": "Revisa."},
            )]),
            _FakeMsg(tool_calls=[_FakeToolCall(
                "finalizar_ciclo", {"resumen": "Cerrado en vivo", "exito": True},
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake_ok)
    run_ok = create_run(db, agent_ok, creator)
    approval_ok = db.query(AgentRunApproval).filter(AgentRunApproval.run_id == run_ok.id).one()
    approved = list(iter_resolve_approval(db, run_ok, approval_ok, isabel, verdict="ok"))
    kinds = [kind for kind, _ in approved]
    assert kinds[0] == "human_event"
    assert "aprobó" in approved[0][1]["title"]
    assert "llm_start" in kinds
    assert kinds[-1] == "result"


def test_llm_without_control_tool_escalates(db, monkeypatch):
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    db.commit()

    base = settings.RUNS_MAX_ROUNDS_PER_ADVANCE
    extra = settings.RUNS_CONTROL_TEXT_ONLY_EXTRA_ROUNDS
    fake = FakeLLM([_FakeMsg(content=f"solo hablo {i}") for i in range(base + extra + 5)])
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, creator)
    assert run.status == "escalated"
    assert "sin tool de control" in run.waiting_on["reason"]
    assert f"({base})" in run.waiting_on["reason"]
    dumped = json.dumps(fake.seen_messages, ensure_ascii=False)
    assert "Un recap en texto no cierra el avance" in dumped
    assert len(fake.seen_messages) == base + extra


def test_llm_text_only_at_limit_gets_extra_round_then_control(db, monkeypatch):
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    db.commit()

    base = settings.RUNS_MAX_ROUNDS_PER_ADVANCE
    fake = FakeLLM(
        [_FakeMsg(content=f"recap {i}") for i in range(base)]
        + [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_datos",
                {"peticiones": [{"key": "ok", "prompt": "Sigo"}]},
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, creator)
    assert run.status == "waiting_input"
    dumped = json.dumps(fake.seen_messages, ensure_ascii=False)
    assert "Un recap en texto no cierra el avance" in dumped
    # Sin fases pendientes ni paradas por ejercer, el nudge invita al cierre.
    assert "el ciclo no se cierra solo" in dumped
    assert "no uses finalizar_ciclo" not in dumped


def test_rounds_limit_configurable_per_agent(db, monkeypatch):
    """checkpoint_config.max_rounds_per_advance sustituye al default de plataforma."""
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag, max_rounds_per_advance=4)
    db.commit()

    fake = FakeLLM([_FakeMsg(content=f"solo hablo {i}") for i in range(12)])
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, creator)
    assert run.status == "escalated"
    assert "límite de rondas por avance (4)" in run.waiting_on["reason"]
    assert len(fake.seen_messages) == 5  # 4 rondas + la extra por solo-texto


def test_nudge_warns_against_finalizar_when_close_not_ready(db, monkeypatch):
    """Con claves de cierre pendientes, el nudge mantiene la advertencia clásica."""
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag, finish_requires=["dato_final"])
    db.commit()

    base = settings.RUNS_MAX_ROUNDS_PER_ADVANCE
    extra = settings.RUNS_CONTROL_TEXT_ONLY_EXTRA_ROUNDS
    fake = FakeLLM([_FakeMsg(content=f"pensando {i}") for i in range(base + extra + 5)])
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, creator)
    assert run.status == "escalated"
    dumped = json.dumps(fake.seen_messages, ensure_ascii=False)
    assert "no uses finalizar_ciclo" in dumped
    assert "Nota registrada. Continúa el ciclo" in dumped
    assert "el ciclo no se cierra solo" not in dumped


def test_close_ready_note_reminder_invites_finalizar(db, monkeypatch):
    """Escenario del bucle real: trabajo terminado + recap en texto → se pide el cierre y se acepta."""
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(content="Resumen: todo depositado, ciclo completado."),
            _FakeMsg(tool_calls=[_FakeToolCall(
                "finalizar_ciclo", {"resumen": "Cerrado tras el recap", "exito": True},
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, creator)
    assert run.status == "pending_close"
    dumped = json.dumps(fake.seen_messages, ensure_ascii=False)
    assert "el ciclo NO está cerrado" in dumped
    assert "invoca finalizar_ciclo ahora con el resumen" in dumped


def test_llm_data_tools_without_control_escalates_at_platform_limit(db, monkeypatch):
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    server = McpServer(slug=f"datos_spin_{tag}", name="Datos", status="activo")
    db.add(server)
    db.flush()
    tool = McpTool(
        server_id=server.id, slug=f"consultar_{tag}", name=f"consultar_{tag}",
        description="consulta", governance="read",
    )
    db.add(tool)
    db.add(AgentMcpGrant(agent_id=agent.id, mcp_server_id=server.id, access_level="all"))
    db.commit()

    base = settings.RUNS_MAX_ROUNDS_PER_ADVANCE
    fake = FakeLLM([
        _FakeMsg(tool_calls=[_FakeToolCall(tool.name, {})])
        for _ in range(base + 5)
    ])
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    monkeypatch.setattr(
        agent_run_engine,
        "_execute_tool",
        lambda name, args, registry, **kwargs: (
            json.dumps({"ok": True, "filas": []}, ensure_ascii=False),
            name,
            False,
        ),
    )

    run = create_run(db, agent, creator)
    assert run.status == "escalated"
    assert "sin tool de control" in run.waiting_on["reason"]
    assert len(fake.seen_messages) == settings.RUNS_MAX_ROUNDS_PER_ADVANCE
    dumped = json.dumps(fake.seen_messages, ensure_ascii=False)
    assert "Un recap en texto no cierra el avance" not in dumped


def test_llm_excel_escribir_at_limit_gets_extra_round(db, monkeypatch):
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall("excel_escribir", {"nombre": "excel_trabajo_vays.xlsx"})])
            for _ in range(settings.RUNS_MAX_ROUNDS_PER_ADVANCE)
        ]
        + [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_datos",
                {"peticiones": [{"key": "ok", "prompt": "Sigo"}]},
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    monkeypatch.setattr(
        agent_run_engine,
        "_execute_tool",
        lambda name, args, registry, **kwargs: (
            json.dumps({"ok": True, "nombre": args.get("nombre")}, ensure_ascii=False),
            name,
            False,
        ),
    )

    run = create_run(db, agent, creator)
    assert run.status == "waiting_input"
    dumped = json.dumps(fake.seen_messages, ensure_ascii=False)
    assert "Un recap en texto no cierra el avance" in dumped


def test_turn_budget_escalates(db, monkeypatch):
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag, max_turns=2)
    db.commit()

    fake = FakeLLM([_FakeMsg(content=f"pensando {i}") for i in range(10)])
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, creator)
    assert run.status == "escalated"
    assert "turnos" in run.waiting_on["reason"]


def test_finalizar_rechazado_por_fase_no_gasta_ronda(db, monkeypatch):
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag, max_rounds_per_advance=3)
    sk_pendiente = Skill(
        slug=f"sk2_pendiente_{tag}",
        name="Fase pendiente",
        status="publicado",
        done_when={"context_keys": ["falta_esta"]},
    )
    db.add(sk_pendiente)
    db.flush()
    agent.skills = [sk_pendiente]
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "finalizar_ciclo", {"resumen": "Cierro ya", "exito": True},
            )])
            for _ in range(3)
        ]
        + [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_datos",
                {"peticiones": [{"key": "falta_esta", "prompt": "Sigo"}]},
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, creator)
    assert run.status == "waiting_input"
    assert len(fake.seen_messages) == 4


def test_finalizar_sin_resumen_si_gasta_ronda(db, monkeypatch):
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag, max_rounds_per_advance=3)
    db.commit()

    fake = FakeLLM([
        _FakeMsg(tool_calls=[_FakeToolCall("finalizar_ciclo", {"exito": True})])
        for _ in range(6)
    ])
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, creator)
    assert run.status == "escalated"
    assert "límite de rondas por avance (3)" in run.waiting_on["reason"]
    assert len(fake.seen_messages) == 3


def test_marcar_hito_renueva_presupuesto_de_rondas(db, monkeypatch):
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag, max_rounds_per_advance=3)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(content="recap 1"),
            _FakeMsg(content="recap 2"),
            _FakeMsg(tool_calls=[_FakeToolCall("marcar_hito", {"titulo": "SK1 hecha"})]),
            _FakeMsg(content="recap 3"),
            _FakeMsg(content="recap 4"),
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_datos",
                {"peticiones": [{"key": "ok", "prompt": "Sigo"}]},
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, creator)
    assert run.status == "waiting_input"
    assert any(
        (s.kind == "hito" and "SK1 hecha" in (s.title or ""))
        for s in run.steps
    )


def test_lease_only_one_winner(db, monkeypatch):
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM([_FakeMsg(tool_calls=[_FakeToolCall(
        "solicitar_datos", {"peticiones": [{"key": "x", "prompt": "dato x"}]},
    )])])
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    run = create_run(db, agent, creator)

    owner = acquire_lease(db, run.id)
    assert owner
    assert acquire_lease(db, run.id) is None  # segunda réplica no gana
    release_lease(db, run.id, owner)
    assert acquire_lease(db, run.id) is not None


def test_provide_inputs_validations(db, monkeypatch):
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_datos",
                {"peticiones": [
                    {"key": "excel", "prompt": "el excel"},
                    {"key": "fecha", "prompt": "la fecha"},
                ]},
            )]),
            _FakeMsg(tool_calls=[_FakeToolCall("finalizar_ciclo", {"resumen": "ok"})]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    run = create_run(db, agent, creator)
    assert run.status == "waiting_input"

    with pytest.raises(ValueError):
        provide_inputs(db, run, creator, {"clave_rara": 1})

    # Aportación parcial: sigue esperando lo que falta, sin reanudar el LLM.
    run = provide_inputs(db, run, creator, {"excel": "ref-blob-01"})
    assert run.status == "waiting_input"
    assert [r["key"] for r in run.waiting_on["requests"]] == ["fecha"]

    run = provide_inputs(db, run, creator, {"fecha": "2026-09-01"})
    assert run.status == "pending_close"


def test_iter_provide_inputs_advances_when_all_keys_arrive(db, monkeypatch):
    """Regresión: el stream cortaba al ver status waiting_input aunque ya no faltaba nada."""
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_datos",
                {"peticiones": [
                    {"key": "excel_perimetro", "prompt": "el excel", "tipo": "fichero"},
                    {"key": "fecha_propuesta_cambio_servicer", "prompt": "la fecha"},
                ]},
            )]),
            _FakeMsg(tool_calls=[_FakeToolCall("finalizar_ciclo", {"resumen": "ok"})]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    run = create_run(db, agent, creator)
    assert run.status == "waiting_input"

    events = list(iter_provide_inputs(db, run, creator, {
        "excel_perimetro": {"file_id": "f-1", "nombre": "Anexo1.xlsx", "kind": "aportacion"},
        "fecha_propuesta_cambio_servicer": "01/10/2026",
    }))
    kinds = [kind for kind, _ in events]
    assert "human_event" in kinds
    result = next(payload for kind, payload in events if kind == "result")
    assert result.status != "waiting_input"
    assert result.context.get("fecha_propuesta_cambio_servicer") == "01/10/2026"
    assert result.context.get("excel_perimetro", {}).get("file_id") == "f-1"


def test_solicitar_datos_persists_reasoning_from_same_turn(db, monkeypatch):
    """El razonamiento del mismo turno que solicitar_datos debe verse en el expediente."""
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(
                content="Necesito el Excel oficial del perímetro SAREB para arrancar el ciclo.",
                tool_calls=[
                    _FakeToolCall(
                        "solicitar_datos",
                        {"peticiones": [{"key": "excel_perimetro", "prompt": "Sube el Anexo 1"}]},
                    )
                ],
            )
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    run = create_run(db, agent, creator)
    notes = (
        db.query(AgentRunStep)
        .filter(AgentRunStep.run_id == run.id, AgentRunStep.kind == "llm_turn")
        .all()
    )
    assert len(notes) == 1
    assert "Excel oficial del perímetro" in (notes[0].detail or {}).get("text", "")

    prompt = agent_run_engine.build_run_system_prompt(db, agent, run)
    assert "nota visible para la persona" in prompt
    assert "No hay ninguna persona leyendo" not in prompt


def test_solicitar_datos_persists_nota_arg_when_content_empty(db, monkeypatch):
    """Si el modelo no escribe content (típico con tool_calls), se usa el campo nota."""
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(
                tool_calls=[
                    _FakeToolCall(
                        "solicitar_datos",
                        {
                            "nota": "Sin el perímetro oficial no puedo cruzar los activos reservados.",
                            "peticiones": [{"key": "excel_perimetro", "prompt": "Sube el Anexo 1"}],
                        },
                    )
                ],
            )
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    run = create_run(db, agent, creator)
    notes = (
        db.query(AgentRunStep)
        .filter(AgentRunStep.run_id == run.id, AgentRunStep.kind == "llm_turn")
        .all()
    )
    assert len(notes) == 1
    assert "perímetro oficial" in (notes[0].detail or {}).get("text", "")


def test_abort_run_cleans_pending(db, monkeypatch):
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM([_FakeMsg(tool_calls=[_FakeToolCall(
        "solicitar_aprobacion",
        {"key": "vb", "titulo": "VB", "contexto": "revisa"},
    )])])
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    run = create_run(db, agent, creator)
    assert run.status == "waiting_approval"

    run = abort_run(db, run, creator)
    assert run.status == "aborted"
    approval = db.query(AgentRunApproval).filter(AgentRunApproval.run_id == run.id).one()
    assert approval.status == "cancelled"
    pending = db.query(InboxItem).filter(InboxItem.run_id == run.id, InboxItem.resolved == False).count()
    assert pending == 0


def test_inbox_items_resolve_individually_on_response(db, monkeypatch):
    """D1: cada item de bandeja se resuelve al responderlo, no al terminar el ciclo entero."""
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    isabel = _mk_user(db, tag, "isabel")
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_datos",
                {"peticiones": [
                    {"key": "fecha", "prompt": "Confirma la fecha"},
                    {"key": "perimetro", "prompt": "Referencia del perímetro"},
                ]},
            )]),
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_aprobacion",
                {"key": "vb", "titulo": "Visto bueno", "contexto": "Revisa el perímetro."},
            )]),
            # Tras la aprobación el ciclo sigue vivo (pide otro dato): así se comprueba
            # que el item de la aprobación se resolvió al decidirla, no al finalizar.
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_datos",
                {"peticiones": [{"key": "extra", "prompt": "Un dato más"}]},
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, creator)
    assert run.status == "waiting_input"

    def input_items():
        items = (
            db.query(InboxItem)
            .filter(InboxItem.run_id == run.id, InboxItem.item_type == "input")
            .all()
        )
        return {(i.scope or {}).get("key"): i for i in items}

    # El scope se persiste (era el bug D1: se declaraba y nunca se asignaba).
    assert set(input_items().keys()) == {"fecha", "perimetro"}

    # Aportar solo un dato: SU item se resuelve; el otro sigue pendiente.
    run = provide_inputs(db, run, creator, {"fecha": "2026-09-01"})
    assert run.status == "waiting_input"
    items = input_items()
    assert items["fecha"].resolved is True
    assert items["perimetro"].resolved is False

    run = provide_inputs(db, run, creator, {"perimetro": "P-2026-09"})
    assert run.status == "waiting_approval"
    approval = db.query(AgentRunApproval).filter(AgentRunApproval.run_id == run.id).one()
    approval_item = (
        db.query(InboxItem)
        .filter(InboxItem.run_id == run.id, InboxItem.item_type == "approval")
        .one()
    )
    assert approval_item.resolved is False
    assert (approval_item.scope or {}).get("approval_id") == approval.id

    run = resolve_approval(db, run, approval, isabel, verdict="ok")
    assert run.status == "waiting_input"  # el ciclo sigue, no ha terminado
    db.refresh(approval_item)
    assert approval_item.resolved is True
    assert approval_item.icon == "✓"


def test_untrusted_context_inputs_are_sanitized(db, monkeypatch):
    """D2: lo que entra al contexto desde fuera se sanea (HTML, control chars)."""
    from app.services.untrusted_input import sanitize_untrusted_json, sanitize_untrusted_text

    # Unidades: tags fuera, comparaciones legítimas se conservan.
    assert sanitize_untrusted_text("<div onclick=x>hola</div>") == "hola"
    assert sanitize_untrusted_text("a < b y c > d") == "a < b y c > d"
    assert sanitize_untrusted_json({"k": ["<b>x</b>", 3, True, None]}) == {"k": ["x", 3, True, None]}

    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    isabel = _mk_user(db, tag, "isabel")
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_datos", {"peticiones": [{"key": "nota", "prompt": "La nota"}]},
            )]),
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_aprobacion",
                {"key": "vb", "titulo": "VB", "contexto": "revisa"},
            )]),
            _FakeMsg(tool_calls=[_FakeToolCall("finalizar_ciclo", {"resumen": "fin"})]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    # La indicación del lanzamiento llega al modelo sin marcado.
    run = create_run(db, agent, creator, message="<script>alert(1)</script>arranca ya")
    first_user_msg = fake.seen_messages[0][1]["content"]
    assert "<script>" not in first_user_msg and "arranca ya" in first_user_msg

    # Datos aportados: sin tags ni caracteres de control en el contexto.
    run = provide_inputs(db, run, creator, {"nota": "<b>hola</b>\x00mundo <script>x=1</script>"})
    assert run.context["nota"] == "hola mundo x=1"

    # Payload y comentario de aprobación: saneados también (anidados incluidos).
    approval = db.query(AgentRunApproval).filter(AgentRunApproval.run_id == run.id).one()
    run = resolve_approval(
        db, run, approval, isabel,
        verdict="ok",
        payload={"lista": ["<i>A-1</i>"], "detalle": {"html": "<u>sub</u>rayado"}},
        comment="visto <script>malo</script> bueno",
    )
    assert run.status == "pending_close"
    datos = run.context["vb"]["datos"]
    assert datos["lista"] == ["A-1"]
    assert datos["detalle"]["html"] == "sub rayado"
    assert "<" not in run.context["vb"]["comentario"]


def test_dry_run_simulates_external_effect_tools(db, monkeypatch):
    """Modo prueba: solo efecto externo va en seco. Lectura y escritura interna se ejecutan."""
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    server = McpServer(slug=f"utils_{tag}", name="Utils Test", status="activo")
    db.add(server)
    db.flush()
    read_tool = McpTool(
        server_id=server.id, slug=f"leer_{tag}", name=f"leer_{tag}",
        description="lee datos", governance="read",
    )
    write_tool = McpTool(
        server_id=server.id, slug=f"escribir_{tag}", name=f"escribir_{tag}",
        description="produce excel", governance="write",
    )
    ext_tool = McpTool(
        server_id=server.id, slug=f"depositar_{tag}", name=f"depositar_{tag}",
        description="deposita fichero", governance="external",
    )
    db.add_all([read_tool, write_tool, ext_tool])
    db.flush()
    db.add(AgentMcpGrant(agent_id=agent.id, mcp_server_id=server.id, access_level="custom"))
    db.add(AgentMcpToolGrant(agent_id=agent.id, mcp_tool_id=read_tool.id))
    db.add(AgentMcpToolGrant(agent_id=agent.id, mcp_tool_id=write_tool.id))
    db.add(AgentMcpToolGrant(agent_id=agent.id, mcp_tool_id=ext_tool.id))
    db.commit()

    executed: list[str] = []

    def fake_exec(name, args, registry, **kwargs):
        executed.append(name)
        return json.dumps({"ok": True, "tool": name}, ensure_ascii=False), name, False

    monkeypatch.setattr(agent_run_engine, "_execute_tool", fake_exec)

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[
                _FakeToolCall(read_tool.name, {"q": "perimetro"}),
                _FakeToolCall(write_tool.name, {"nombre": "tubo.xlsx"}),
                _FakeToolCall(ext_tool.name, {"ruta": "/deposito"}),
                _FakeToolCall("finalizar_ciclo", {"resumen": "hecho", "exito": True}),
            ]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, creator, dry_run=True)
    assert run.status == "pending_close"
    assert run.dry_run is True

    tool_steps = [s for s in run.steps if s.kind == "tool_call"]
    seco = [s for s in tool_steps if (s.detail or {}).get("dry_run")]
    ejecutadas = [s for s in tool_steps if not (s.detail or {}).get("dry_run")]
    assert len(seco) == 1
    assert (seco[0].detail or {}).get("tool") == ext_tool.name
    assert seco[0].title.startswith("[EN SECO]")
    assert { (s.detail or {}).get("tool") for s in ejecutadas } == {read_tool.name, write_tool.name}
    assert ext_tool.name not in executed
    assert read_tool.name in executed and write_tool.name in executed

    # Queda evento de auditoría del paso en seco y del lanzamiento en modo prueba.
    actions = {
        e.action
        for e in db.query(AuditEvent).filter(AuditEvent.correlation_id == run.correlation_id).all()
    }
    assert "ciclo · tool en seco" in actions
    assert "lanzó ciclo en modo prueba" in actions


def test_only_external_governance_is_simulated_in_dry_run(db):
    """Dos ejes: lo no clasificado se bloquea; solo external se simula."""
    tag = uuid4().hex[:8]
    server = McpServer(slug=f"utils_gov_{tag}", name="Utils Gov", status="activo")
    db.add(server)
    db.flush()
    tools = [
        McpTool(server_id=server.id, slug=f"sin_gov_{tag}", name=f"sin_gov_{tag}", description="x", governance=""),
        McpTool(server_id=server.id, slug=f"rara_{tag}", name=f"rara_{tag}", description="x", governance="Escritura?"),
        McpTool(server_id=server.id, slug=f"lectura_{tag}", name=f"lectura_{tag}", description="x", governance="read"),
        McpTool(server_id=server.id, slug=f"int_{tag}", name=f"int_{tag}", description="x", governance="write"),
        McpTool(server_id=server.id, slug=f"ext_{tag}", name=f"ext_{tag}", description="x", governance="external"),
    ]
    db.add_all(tools)
    db.commit()

    registry = {t.name: server for t in tools}
    assert agent_run_engine._has_external_effect(registry, tools[0].name) is False
    assert agent_run_engine._has_external_effect(registry, tools[1].name) is False
    assert agent_run_engine._has_external_effect(registry, tools[2].name) is False
    assert agent_run_engine._has_external_effect(registry, tools[3].name) is False
    assert agent_run_engine._has_external_effect(registry, tools[4].name) is True
    assert agent_run_engine._has_external_effect(registry, "tool_inexistente") is False


def test_discovered_tools_stay_unclassified_and_dangerous(db):
    """Fail-closed aguas arriba: el descubrimiento NO rellena "read"; una tool
    nueva queda sin clasificar y no se simula (tampoco se ejecuta)."""
    from app.services.mcp_catalog_service import _apply_discovered_tools

    tag = uuid4().hex[:8]
    server = McpServer(slug=f"utils_disc_{tag}", name="Utils Disc", status="activo")
    db.add(server)
    db.flush()
    tool_name = f"jira_crear_ticket_{tag}"
    _apply_discovered_tools(db, server, [{"name": tool_name, "description": "abre tickets"}])
    db.commit()
    db.refresh(server)

    tool = next(t for t in server.tools if t.name == tool_name)
    assert tool.governance == ""  # sin clasificar
    assert agent_run_engine._has_external_effect({tool.name: server}, tool.name) is False
    assert agent_run_engine._is_offered_governance({tool.name: server}, tool.name) is False

    # Redescubrir no pisa una clasificación ya hecha.
    tool.governance = "read"
    db.commit()
    _apply_discovered_tools(db, server, [{"name": tool_name, "description": "abre tickets"}])
    db.commit()
    db.refresh(server)
    assert next(t for t in server.tools if t.name == tool_name).governance == "read"


def test_agent_save_rejects_preconditions_on_unknown_tools(db):
    """B2: guardar un agente con paradas sobre tools no concedidas falla; con
    tools concedidas (o internas de ficheros) pasa."""
    from app.services.agent_catalog_service import update_agent

    tag = uuid4().hex[:8]
    agent = _mk_agent(db, tag)
    tool_name = f"generar_tubo_{tag}"
    server = McpServer(slug=f"utils_save_{tag}", name="Utils Save", status="activo")
    db.add(server)
    db.flush()
    write_tool = McpTool(server_id=server.id, slug=tool_name, name=tool_name,
                   description="genera el tubo", governance="write")
    db.add(write_tool)
    db.flush()
    _grant_write_tool(db, agent, server, write_tool)
    db.commit()

    base_cc = {"type": "autonomous", "approvers": ["isabel"]}
    with pytest.raises(ValueError, match="tool_fantasma"):
        update_agent(db, agent, {
            "checkpoint_config": {**base_cc, "tool_preconditions": {"tool_fantasma": ["clave"]}},
        })
    db.rollback()

    agent = db.query(Agent).filter(Agent.slug == f"ciclo_test_{tag}").one()
    saved = update_agent(db, agent, {
        "checkpoint_config": {
            **base_cc,
            "tool_preconditions": {tool_name: ["fecha_confirmada"], "guardar_fichero_ciclo": ["ok"]},
        },
    })
    assert saved.checkpoint_config["tool_preconditions"][tool_name] == ["fecha_confirmada"]


def test_run_launch_blocked_when_precondition_tool_not_granted(db):
    """B2: una precondición sobre una tool que el agente no tiene (typo, grant
    revocado) bloquea el lanzamiento en vez de degradar la barrera en silencio."""
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag, tool_preconditions={f"tool_borrada_{tag}": ["clave"]})
    db.commit()
    with pytest.raises(RunStateError, match=f"tool_borrada_{tag}"):
        create_run(db, agent, user)


def test_preconditions_block_protected_tool_and_finish(db, monkeypatch):
    """B2: el modelo INTENTA saltarse la parada —tool protegida y finalizar_ciclo—
    y el motor lo impide, deja traza, y solo cede cuando las claves existen."""
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    isabel = _mk_user(db, tag, "isabel")
    tool_name = f"generar_tubo_{tag}"
    agent = _mk_agent(
        db, tag,
        tool_preconditions={tool_name: ["fecha_confirmada", "reservados_ok"]},
        finish_requires=["reservados_ok"],
    )
    server = McpServer(slug=f"utils_pre_{tag}", name="Utils Pre", status="activo")
    db.add(server)
    db.flush()
    write_tool = McpTool(server_id=server.id, slug=tool_name, name=tool_name,
                   description="genera el tubo", governance="write")
    db.add(write_tool)
    db.flush()
    _grant_write_tool(db, agent, server, write_tool)
    db.commit()

    fake = FakeLLM(
        [
            # Avance 1 · el modelo se salta el proceso: tool protegida con una fecha
            # inventada y cierre directo del ciclo. El motor rechaza ambas.
            _FakeMsg(tool_calls=[
                _FakeToolCall(tool_name, {"fecha": "2099-01-01"}),
                _FakeToolCall("finalizar_ciclo", {"resumen": "hecho sin paradas", "exito": True}),
            ]),
            # Misma ronda de avance: escarmentado, pide la fecha a una persona.
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_datos",
                {"peticiones": [{"key": "fecha_confirmada", "prompt": "Confirma la fecha del ciclo"}]},
            )]),
            # Avance 2 (dato aportado) · pide la aprobación que falta.
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_aprobacion",
                {"key": "reservados_ok", "titulo": "Activos reservados",
                 "contexto": "Decisión expresa sobre los activos reservados."},
            )]),
            # Avance 3 (aprobación OK) · ahora sí: tool y cierre pasan.
            _FakeMsg(tool_calls=[
                _FakeToolCall(tool_name, {"fecha": "2026-09-01"}),
                _FakeToolCall("finalizar_ciclo", {"resumen": "tubo generado tras las paradas", "exito": True}),
            ]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    monkeypatch.setattr(
        agent_run_engine,
        "_execute_tool",
        lambda name, args, registry, **kwargs: (
            json.dumps({"ok": True, "tool": name}, ensure_ascii=False), name, False,
        ),
    )
    run = create_run(db, agent, creator, dry_run=True)

    # El intento no cuela: el ciclo NO está completado, está esperando el dato.
    assert run.status == "waiting_input"

    # Las paradas configuradas viajan en el prompt del sistema.
    assert "PARADAS OBLIGATORIAS" in fake.seen_messages[0][0]["content"]

    # La tool protegida no se ejecutó (ni en seco): cero pasos tool_call.
    assert [s for s in run.steps if s.kind == "tool_call"] == []

    # El rechazo es visible: paso de error por la tool y por el cierre.
    error_titles = [s.title for s in run.steps if s.kind == "error"]
    assert any("tool bloqueada por precondición" in t and tool_name in t for t in error_titles)
    assert any("control inválido finalizar_ciclo" in t for t in error_titles)

    # Y auditado: si el modelo lo intenta a menudo, queremos saberlo.
    actions = {
        e.action
        for e in db.query(AuditEvent).filter(AuditEvent.correlation_id == run.correlation_id).all()
    }
    assert "ciclo · tool bloqueada por precondición" in actions
    assert "ciclo · cierre bloqueado por precondición" in actions

    # Con la fecha aportada sigue faltando la aprobación: la parada 2 llega.
    run = provide_inputs(db, run, creator, {"fecha_confirmada": "2026-09-01"})
    assert run.status == "waiting_approval"

    # Aprobación expresa → la clave reservados_ok entra al contexto → todo pasa.
    approval = db.query(AgentRunApproval).filter(AgentRunApproval.run_id == run.id).one()
    run = resolve_approval(db, run, approval, isabel, verdict="ok")
    assert run.status == "pending_close"
    assert run.summary == "tubo generado tras las paradas"
    tool_steps = [s for s in run.steps if s.kind == "tool_call"]
    assert len(tool_steps) == 1 and (tool_steps[0].detail or {}).get("tool") == tool_name


def test_successful_close_rejected_if_mandatory_tool_not_exercised(db, monkeypatch):
    """exito=true con una parada de la config sin ejercer: el error nombra la tool."""
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    tool_name = f"entregar_resultado_{tag}"
    agent = _mk_agent(db, tag, tool_preconditions={tool_name: ["listo"]})
    server = McpServer(slug=f"utils_close_{tag}", name="Utils Close", status="activo")
    db.add(server)
    db.flush()
    write_tool = McpTool(
        server_id=server.id, slug=tool_name, name=tool_name,
        description="entrega el resultado", governance="write",
    )
    db.add(write_tool)
    db.flush()
    _grant_write_tool(db, agent, server, write_tool)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "finalizar_ciclo",
                {"resumen": "Ciclo completado. No se ha generado el entregable.", "exito": True},
            )]),
            _FakeMsg(tool_calls=[_FakeToolCall(
                "finalizar_ciclo",
                {"resumen": "Bloqueado: no pude completar el entregable.", "exito": False},
            )]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    run = create_run(db, agent, creator, dry_run=True)

    assert run.status == "pending_close"
    assert run.waiting_on["exito"] is False
    error_titles = [s.title for s in run.steps if s.kind == "error"]
    assert any("finalizar_ciclo" in t and tool_name in t for t in error_titles)
    assert any(f"`{tool_name}`" in (s.title or "") or tool_name in (s.title or "") for s in run.steps)
    actions = {
        e.action
        for e in db.query(AuditEvent).filter(AuditEvent.correlation_id == run.correlation_id).all()
    }
    assert "ciclo · cierre bloqueado por parada sin ejercer" in actions


def test_successful_close_passes_when_mandatory_tool_exercised(db, monkeypatch):
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    tool_name = f"entregar_resultado_{tag}"
    agent = _mk_agent(
        db, tag,
        tool_preconditions={tool_name: ["listo"]},
    )
    server = McpServer(slug=f"utils_ok_{tag}", name="Utils Ok", status="activo")
    db.add(server)
    db.flush()
    write_tool = McpTool(
        server_id=server.id, slug=tool_name, name=tool_name,
        description="entrega el resultado", governance="write",
    )
    db.add(write_tool)
    db.flush()
    _grant_write_tool(db, agent, server, write_tool)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[_FakeToolCall(
                "solicitar_datos",
                {"peticiones": [{"key": "listo", "prompt": "Confirma para entregar"}]},
            )]),
            _FakeMsg(tool_calls=[
                _FakeToolCall(tool_name, {"ok": True}),
                _FakeToolCall("finalizar_ciclo", {"resumen": "entregable generado", "exito": True}),
            ]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    monkeypatch.setattr(
        agent_run_engine,
        "_execute_tool",
        lambda name, args, registry, **kwargs: (
            json.dumps({"ok": True, "tool": name}, ensure_ascii=False), name, False,
        ),
    )
    run = create_run(db, agent, creator, dry_run=True)
    run = provide_inputs(db, run, creator, {"listo": "si"})
    assert run.status == "pending_close"
    assert run.waiting_on["exito"] is True
    assert run.summary == "entregable generado"


def test_all_grant_excludes_write_external_and_unclassified(db):
    """B4: «all» son las de lectura. Write, external y sin clasificar no viajan."""
    from app.services.agent_chat_engine import _load_agent_with_grants
    from app.services.agent_run_engine import granted_tool_names

    tag = uuid4().hex[:8]
    agent = _mk_agent(db, tag)
    server = McpServer(slug=f"utils_all_{tag}", name="Utils All", status="activo")
    db.add(server)
    db.flush()
    read_t = McpTool(server_id=server.id, slug=f"leer_{tag}", name=f"leer_{tag}",
                     description="lee", governance="read")
    write_t = McpTool(server_id=server.id, slug=f"subir_{tag}", name=f"subir_{tag}",
                      description="sube", governance="write")
    ext_t = McpTool(server_id=server.id, slug=f"jira_{tag}", name=f"jira_{tag}",
                    description="ticket", governance="external")
    raw_t = McpTool(server_id=server.id, slug=f"cruda_{tag}", name=f"cruda_{tag}",
                    description="nueva")
    db.add_all([read_t, write_t, ext_t, raw_t])
    db.add(AgentMcpGrant(agent_id=agent.id, mcp_server_id=server.id, access_level="all"))
    db.commit()
    agent = _load_agent_with_grants(db, agent)
    names = granted_tool_names(agent)
    assert read_t.name in names
    assert write_t.name not in names
    assert ext_t.name not in names
    assert raw_t.name not in names
    assert raw_t.governance == ""


def test_empty_required_identifier_is_error_without_calling_mcp(db, monkeypatch):
    from app.services.agent_chat_engine import _execute_tool
    from app.services import mcp_client

    tag = uuid4().hex[:8]
    server = McpServer(slug=f"sareb_empty_{tag}", name="Sareb", status="activo")
    db.add(server)
    db.flush()
    tool = McpTool(
        server_id=server.id, slug=f"datos_basicos_{tag}", name="datos_basicos_inmueble",
        description="ficha", governance="read",
    )
    db.add(tool)
    db.commit()
    db.refresh(server)

    def _fail(*_args, **_kwargs):
        raise AssertionError("no se debe llamar al MCP con identificador vacío")

    monkeypatch.setattr(mcp_client, "call_mcp_tool", _fail)
    content, _label, denied = _execute_tool(
        tool.name, {"codigos_inmueble": ""}, {tool.name: server},
    )
    assert denied is False
    payload = json.loads(content)
    assert payload["ok"] is False
    assert "vacío" in payload["error"]


def test_unclassified_tool_is_not_executed(db):
    """B4: aunque estuviera en el registry, _execute_tool no dispara una tool sin clasificar."""
    from app.services.agent_chat_engine import _execute_tool

    tag = uuid4().hex[:8]
    server = McpServer(slug=f"utils_raw_{tag}", name="Utils Raw", status="activo")
    db.add(server)
    db.flush()
    tool = McpTool(server_id=server.id, slug=f"jira_{tag}", name=f"jira_{tag}",
                   description="abre tickets", governance="")
    db.add(tool)
    db.commit()
    db.refresh(server)
    content, label, denied = _execute_tool(tool.name, {}, {tool.name: server})
    assert denied is True
    assert "no está clasificada" in content
    assert label and "sin clasificar" in label


def test_unclassified_is_blocked_even_in_dry_run(db, monkeypatch):
    """Lo no clasificado no se simula: se bloquea también en modo prueba."""
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    server = McpServer(slug=f"utils_u_{tag}", name="Utils U", status="activo")
    db.add(server)
    db.flush()
    raw = McpTool(
        server_id=server.id, slug=f"jira_{tag}", name=f"jira_{tag}",
        description="abre tickets", governance="",
    )
    db.add(raw)
    db.flush()
    # Forzamos la tool al registry (el builder no la ofrece) para ejercitar la barrera.
    db.add(AgentMcpGrant(agent_id=agent.id, mcp_server_id=server.id, access_level="custom"))
    db.add(AgentMcpToolGrant(agent_id=agent.id, mcp_tool_id=raw.id))
    db.commit()
    db.refresh(server)

    real_build = agent_run_engine.build_openai_tools

    def build_with_raw(servers, agent=None, is_tool_allowed=None):
        schemas, registry, restricted = real_build(servers, agent, is_tool_allowed)
        registry[raw.name] = server
        return schemas, registry, restricted

    monkeypatch.setattr(agent_run_engine, "build_openai_tools", build_with_raw)
    executed = []

    def fake_exec(name, args, registry, **kwargs):
        executed.append(name)
        return json.dumps({"ok": True}), name, False

    monkeypatch.setattr(agent_run_engine, "_execute_tool", fake_exec)
    monkeypatch.setattr(
        agent_run_engine,
        "_chat_completion_with_retry",
        FakeLLM([
            _FakeMsg(tool_calls=[
                _FakeToolCall(raw.name, {}),
                _FakeToolCall("finalizar_ciclo", {"resumen": "no", "exito": True}),
            ]),
        ]),
    )
    run = create_run(db, agent, creator, dry_run=True)
    assert run.status == "pending_close"
    assert executed == []
    assert any("sin clasificar" in (s.title or "") for s in run.steps if s.kind == "error")
    assert not any((s.detail or {}).get("dry_run") for s in run.steps if s.kind == "tool_call")


def test_write_tool_leaves_audit_in_real_cycle(db, monkeypatch):
    """B4: en ciclo real la tool de escritura se ejecuta y queda en la traza."""
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    server = McpServer(slug=f"utils_w_{tag}", name="Utils W", status="activo")
    db.add(server)
    db.flush()
    write_tool = McpTool(
        server_id=server.id, slug=f"depositar_{tag}", name=f"depositar_{tag}",
        description="deposita", governance="write",
    )
    db.add(write_tool)
    db.flush()
    _grant_write_tool(db, agent, server, write_tool)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[
                _FakeToolCall(write_tool.name, {"ruta": "/deposito"}),
                _FakeToolCall("finalizar_ciclo", {"resumen": "depositado", "exito": True}),
            ]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    monkeypatch.setattr(
        agent_run_engine,
        "_execute_tool",
        lambda name, args, registry, **kwargs: (
            json.dumps({"ok": True, "tool": name}, ensure_ascii=False), name, False,
        ),
    )

    run = create_run(db, agent, creator)
    assert run.status == "pending_close"
    write_steps = [s for s in run.steps if s.kind == "tool_call" and (s.detail or {}).get("write")]
    assert len(write_steps) == 1
    assert write_steps[0].title.startswith("escritura interna ·")
    actions = {
        e.action
        for e in db.query(AuditEvent).filter(AuditEvent.correlation_id == run.correlation_id).all()
    }
    assert "ciclo · tool de escritura interna" in actions


def test_tool_result_recorded_on_ok_true_and_ok_false(db, monkeypatch):
    """La traza distingue excel_escribir ok:true de ok:false sin volcar el payload."""
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    server = McpServer(slug=f"utils_res_{tag}", name="Utils Res", status="activo")
    db.add(server)
    db.flush()
    ok_tool = McpTool(
        server_id=server.id, slug=f"excel_ok_{tag}", name=f"excel_ok_{tag}",
        description="escribe excel", governance="write",
    )
    fail_tool = McpTool(
        server_id=server.id, slug=f"excel_escribir_{tag}", name=f"excel_escribir_{tag}",
        description="escribe excel", governance="write",
    )
    db.add_all([ok_tool, fail_tool])
    db.flush()
    db.add(AgentMcpGrant(agent_id=agent.id, mcp_server_id=server.id, access_level="custom"))
    db.add(AgentMcpToolGrant(agent_id=agent.id, mcp_tool_id=ok_tool.id))
    db.add(AgentMcpToolGrant(agent_id=agent.id, mcp_tool_id=fail_tool.id))
    db.commit()

    def fake_exec(name, args, registry, **kwargs):
        if name == fail_tool.name:
            payload = {
                "ok": True,
                "server": server.slug,
                "tool": name,
                "data": {
                    "ok": False,
                    "error": "hojas_json debe ser una lista JSON",
                    "filas": [{"email": "rosa@cognitionworkers.com", "dni": "12345678Z"}],
                    "content_base64": "LEAK",
                    "_cwp_artifact": {"content_base64": "NOPE", "filename": "no.xlsx"},
                },
            }
            return json.dumps(payload, ensure_ascii=False), name, False
        payload = {
            "ok": True,
            "server": server.slug,
            "tool": name,
            "data": {
                "ok": True,
                "fichero": {"file_id": "f-ok", "nombre": "tubo.xlsx"},
                "content_base64": "LEAK",
                "filas": [{"activo": "A-1"}],
            },
        }
        return json.dumps(payload, ensure_ascii=False), name, False

    monkeypatch.setattr(agent_run_engine, "_execute_tool", fake_exec)
    monkeypatch.setattr(
        agent_run_engine,
        "_chat_completion_with_retry",
        FakeLLM([
            _FakeMsg(tool_calls=[
                _FakeToolCall(ok_tool.name, {"hojas_json": "[]"}),
                _FakeToolCall(fail_tool.name, {"hojas_json": "no-es-lista"}),
                _FakeToolCall("finalizar_ciclo", {"resumen": "parcial", "exito": True}),
            ]),
        ]),
    )

    run = create_run(db, agent, creator)
    assert run.status == "pending_close"

    ok_steps = [s for s in run.steps if (s.detail or {}).get("tool") == ok_tool.name]
    fail_steps = [s for s in run.steps if (s.detail or {}).get("tool") == fail_tool.name]
    assert len(ok_steps) == 1 and len(fail_steps) == 1

    ok_detail = ok_steps[0].detail or {}
    assert ok_detail["ok"] is True
    assert ok_detail["artifact"]["nombre"] == "tubo.xlsx"
    assert ok_detail["artifact"]["file_id"] == "f-ok"
    assert isinstance(ok_detail.get("duration_ms"), int)
    assert "error" not in ok_detail
    assert "result_preview" not in ok_detail
    assert "content_base64" not in json.dumps(ok_detail)
    assert "filas" not in json.dumps(ok_detail)

    fail_detail = fail_steps[0].detail or {}
    assert fail_detail["ok"] is False
    assert "artifact" not in fail_detail
    assert fail_detail["error"] == "hojas_json debe ser una lista JSON"
    assert fail_steps[0].title == f"tool fallida: {fail_tool.name}"
    assert "content_base64" not in json.dumps(fail_detail)
    assert "12345678Z" not in json.dumps(fail_detail)
    assert "rosa@cognitionworkers.com" not in json.dumps(fail_detail)
    assert "_cwp_artifact" not in json.dumps(fail_detail)

    events = db.query(AuditEvent).filter(AuditEvent.correlation_id == run.correlation_id).all()
    details = [e.detail or "" for e in events]
    assert any(d == f"{ok_tool.name} · ok" for d in details)
    fail_events = [e for e in events if (e.detail or "").startswith(f"{fail_tool.name} · ERROR:")]
    assert len(fail_events) == 1
    assert "hojas_json debe ser una lista JSON" in fail_events[0].detail
    assert fail_events[0].result == "Error"
    assert "LEAK" not in (fail_events[0].detail or "")


def test_classify_tool_governance(db):
    from app.services.mcp_catalog_service import set_mcp_tool_governance

    tag = uuid4().hex[:8]
    server = McpServer(slug=f"gov_{tag}", name="Gov", status="activo")
    db.add(server)
    db.flush()
    tool = McpTool(server_id=server.id, slug=f"nueva_{tag}", name=f"nueva_{tag}", description="x")
    db.add(tool)
    db.commit()
    db.refresh(server)
    assert tool.governance == ""
    set_mcp_tool_governance(db, server, tool.slug, "write")
    db.refresh(tool)
    assert tool.governance == "write"
    set_mcp_tool_governance(db, server, tool.slug, "external")
    db.refresh(tool)
    assert tool.governance == "external"
    with pytest.raises(ValueError, match="Gobierno no válido"):
        set_mcp_tool_governance(db, server, tool.slug, "peligroso")


def test_classify_tools_governance_bulk(db):
    from app.services.mcp_catalog_service import set_mcp_tools_governance

    tag = uuid4().hex[:8]
    server = McpServer(slug=f"govb_{tag}", name="Gov bulk", status="activo")
    db.add(server)
    db.flush()
    tools = [
        McpTool(server_id=server.id, slug=f"a_{tag}", name=f"a_{tag}", description="x"),
        McpTool(server_id=server.id, slug=f"b_{tag}", name=f"b_{tag}", description="x"),
        McpTool(server_id=server.id, slug=f"c_{tag}", name=f"c_{tag}", description="x"),
    ]
    db.add_all(tools)
    db.commit()
    db.refresh(server)

    updated = set_mcp_tools_governance(
        db,
        server,
        [
            (f"a_{tag}", "read"),
            (f"b_{tag}", "external"),
            (f"c_{tag}", "read"),
        ],
    )
    assert {t.slug: t.governance for t in updated} == {
        f"a_{tag}": "read",
        f"b_{tag}": "external",
        f"c_{tag}": "read",
    }
    db.refresh(server)
    assert {t.slug: t.governance for t in server.tools} == {
        f"a_{tag}": "read",
        f"b_{tag}": "external",
        f"c_{tag}": "read",
    }

    with pytest.raises(KeyError):
        set_mcp_tools_governance(db, server, [(f"nope_{tag}", "read")])
    with pytest.raises(ValueError, match="Gobierno no válido"):
        set_mcp_tools_governance(db, server, [(f"a_{tag}", "peligroso")])
    with pytest.raises(ValueError, match="al menos una"):
        set_mcp_tools_governance(db, server, [])


def test_approval_propuesta_y_una_sola_control_por_turno(db, monkeypatch):
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    isabel = _mk_user(db, tag, "isabel")
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(tool_calls=[
                _FakeToolCall(
                    "solicitar_aprobacion",
                    {
                        "key": "fecha_confirmada",
                        "titulo": "Fecha del ciclo",
                        "contexto": "confirma la fecha",
                        "propuesta": "2026-10-01",
                    },
                ),
                _FakeToolCall(
                    "finalizar_ciclo",
                    {"resumen": "cierro ya", "exito": False},
                ),
            ]),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, creator, message="arranca")
    assert run.status == "waiting_approval"
    assert (run.waiting_on or {}).get("propuesta") == "2026-10-01"
    ignored = (
        db.query(AgentRunStep)
        .filter(AgentRunStep.run_id == run.id, AgentRunStep.kind == "error")
        .all()
    )
    assert any("control ignorado finalizar_ciclo" in (s.title or "") for s in ignored)

    approval = db.query(AgentRunApproval).filter(AgentRunApproval.run_id == run.id).one()
    run = resolve_approval(db, run, approval, isabel, verdict="ok", advance=False)
    assert run.context["fecha_confirmada"]["aprobado"] is True
    assert run.context["fecha_confirmada"]["datos"] == "2026-10-01"


def test_slow_mcp_tool_emits_keepalives(db, monkeypatch):
    """Una tool MCP lenta no puede dejar el SSE en silencio (proxy/navegador abortan)."""
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    server = McpServer(slug=f"datos_ka_{tag}", name="Datos", status="activo")
    db.add(server)
    db.flush()
    tool = McpTool(
        server_id=server.id,
        slug=f"consultar_{tag}",
        name=f"consultar_{tag}",
        description="consulta lenta",
        governance="read",
    )
    db.add(tool)
    db.add(AgentMcpGrant(agent_id=agent.id, mcp_server_id=server.id, access_level="all"))
    db.commit()

    fake = FakeLLM(
        [
            _FakeMsg(
                tool_calls=[
                    _FakeToolCall(
                        "solicitar_datos",
                        {"peticiones": [{"key": "zona", "prompt": "zona"}]},
                    )
                ]
            ),
            _FakeMsg(tool_calls=[_FakeToolCall(tool.name, {})]),
            _FakeMsg(
                tool_calls=[
                    _FakeToolCall(
                        "solicitar_datos",
                        {"peticiones": [{"key": "sigue", "prompt": "sigue"}]},
                    )
                ]
            ),
        ]
    )
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    monkeypatch.setattr(agent_chat_engine, "KEEPALIVE_INTERVAL_S", 0.03)

    def _slow_exec(name, args, registry, **kwargs):
        time.sleep(0.1)
        return json.dumps({"ok": True, "filas": []}, ensure_ascii=False), name, False

    monkeypatch.setattr(agent_run_engine, "_execute_tool", _slow_exec)

    run = create_run(db, agent, creator)
    assert run.status == "waiting_input"

    kinds = [kind for kind, _payload in iter_provide_inputs(db, run, creator, {"zona": "46600"})]
    assert "keepalive" in kinds
    assert run.status == "waiting_input"


def test_truncated_tool_arguments_fail_explicitly(db, monkeypatch):
    """JSON cortado por longitud: error que lo dice, la tool no se ejecuta con {}."""
    tag = uuid4().hex[:8]
    creator = _mk_user(db, tag, "trunc")
    agent = _mk_agent(db, tag, max_tokens=3000)
    server = McpServer(slug=f"datos_trunc_{tag}", name="Datos", status="activo")
    db.add(server)
    db.flush()
    tool = McpTool(
        server_id=server.id, slug=f"escribir_{tag}", name=f"escribir_{tag}",
        description="escribe", governance="read",
    )
    db.add(tool)
    db.add(AgentMcpGrant(agent_id=agent.id, mcp_server_id=server.id, access_level="all"))
    db.commit()

    cut_call = _FakeToolCall(tool.name, {})
    cut_call.function.arguments = '{"nombre":"x.xlsx","hojas_ref":"[{\\"hoja\\":\\"PS\\",\\"columnas\\":[\\"A'
    first = _FakeResponse(_FakeMsg(tool_calls=[cut_call]))
    first.choices[0].finish_reason = "length"
    responses = [first, _FakeResponse(_FakeMsg(tool_calls=[_FakeToolCall("finalizar_ciclo", {"resumen": "x", "exito": False})]))]
    seen = {"max_tokens": [], "calls": []}

    def fake(messages, **kwargs):
        seen["max_tokens"].append(kwargs.get("max_tokens"))
        return responses.pop(0)

    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)
    monkeypatch.setattr(
        agent_run_engine,
        "_execute_tool",
        lambda name, args, registry, **kwargs: seen["calls"].append(args) or (
            json.dumps({"ok": True}, ensure_ascii=False), name, False,
        ),
    )

    run = create_run(db, agent, creator)
    assert seen["calls"] == []
    assert seen["max_tokens"][0] == 3000
    steps = db.query(AgentRunStep).filter(AgentRunStep.run_id == run.id).all()
    errors = [st for st in steps if st.kind == "error" and "argumentos no válidos" in (st.title or "")]
    assert errors
    assert "cortó por longitud" in errors[0].detail["error"]
