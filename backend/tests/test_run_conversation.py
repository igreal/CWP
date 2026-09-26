"""Ciclo conversacional: hitos, mensajes de personas, detención y cierre propuesto."""
import json
from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.core.security import get_password_hash
from app.models.agent import Agent
from app.models.agent_run import AgentRun, AgentRunApproval, RunFile
from app.models.audit_event import AuditEvent
from app.models.inbox_item import InboxItem
from app.models.user import User
from app.services import agent_run_engine
from app.services.agent_run_engine import RunStateError
from app.services.agent_run_service import (
    confirm_close,
    create_run,
    pause_run,
    resume_run,
    send_user_message,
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
        email=f"{prefix}.conv.{tag}@example.com",
        hashed_password=get_password_hash("DemoValid1!"),
        first_name=prefix.capitalize(),
        last_name="Conv",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    return user


def _mk_agent(db, tag: str, **checkpoint_extra) -> Agent:
    agent = Agent(
        slug=f"ciclo_conv_{tag}",
        name="Agente Conversacional Test",
        enabled=True,
        mode="reactive",
        mission="Ejecutar el proceso de ensayo conversacional.",
        routing_users=[],
        checkpoint_config={"type": "autonomous", "approvers": ["isabel"], **checkpoint_extra},
    )
    db.add(agent)
    db.flush()
    return agent


def _audit_actions(db, run) -> set[str]:
    return {
        e.action
        for e in db.query(AuditEvent).filter(AuditEvent.correlation_id == run.correlation_id).all()
    }


def test_marcar_hito_records_step_without_suspending(db, monkeypatch):
    """El agente marca hitos alcanzados: paso visible + auditoría, y el ciclo sigue."""
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM([
        _FakeMsg(tool_calls=[
            _FakeToolCall("marcar_hito", {"titulo": "Perímetro validado", "detalle": "2 activos excluidos"}),
            _FakeToolCall("finalizar_ciclo", {"resumen": "hecho", "exito": True}),
        ]),
    ])
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, user)
    hitos = [s for s in run.steps if s.kind == "hito"]
    assert len(hitos) == 1
    assert hitos[0].title == "Perímetro validado"
    assert (hitos[0].detail or {}).get("detalle") == "2 activos excluidos"
    assert "ciclo · hito alcanzado" in _audit_actions(db, run)
    # No suspendió: en el mismo avance llegó hasta el cierre propuesto.
    assert run.status == "pending_close"


def test_finalizar_proposes_close_and_person_confirms(db, monkeypatch):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM([
        _FakeMsg(tool_calls=[_FakeToolCall(
            "finalizar_ciclo", {"resumen": "Trabajo terminado", "exito": True, "resultado": {"filas": 5}},
        )]),
    ])
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, user)
    assert run.status == "pending_close"
    assert run.summary == "Trabajo terminado"
    assert run.result == {"filas": 5}
    assert run.finished_at is None
    assert run.wake_at is not None  # vencimiento del auto-cierre
    assert run.waiting_on["type"] == "pending_close"
    item = db.query(InboxItem).filter(InboxItem.run_id == run.id, InboxItem.item_type == "close").one()
    assert not item.resolved

    run = confirm_close(db, run, user)
    assert run.status == "completed"
    assert run.finished_at is not None
    db.refresh(item)
    assert item.resolved
    actions = _audit_actions(db, run)
    assert "ciclo · cierre propuesto" in actions
    assert "ciclo · completado" in actions

    # Un cierre ya confirmado no se puede volver a confirmar.
    with pytest.raises(RunStateError):
        confirm_close(db, run, user)


def test_pending_close_auto_closes_when_grace_expires(db, monkeypatch):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM([
        _FakeMsg(tool_calls=[_FakeToolCall("finalizar_ciclo", {"resumen": "listo", "exito": True})]),
    ])
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, user)
    assert run.status == "pending_close"

    # Nadie responde: el plazo vence y el barrido del ticker cierra el ciclo.
    run.wake_at = datetime.utcnow() - timedelta(minutes=1)
    db.commit()
    wake_due_runs(db, limit=500)
    db.expire_all()
    run = db.query(AgentRun).filter(AgentRun.id == run.id).one()
    assert run.status == "completed"
    assert run.finished_at is not None
    assert "ciclo · completado" in _audit_actions(db, run)


def test_message_cancels_pending_close_and_run_continues(db, monkeypatch):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM([
        _FakeMsg(tool_calls=[_FakeToolCall("finalizar_ciclo", {"resumen": "listo", "exito": True})]),
        # Respuesta a la cancelación: retoma el trabajo y vuelve a proponer cierre.
        _FakeMsg(tool_calls=[_FakeToolCall("finalizar_ciclo", {"resumen": "listo tras el ajuste", "exito": True})]),
    ])
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, user)
    assert run.status == "pending_close"

    run = send_user_message(db, run, user, text="falta el activo A-9, revísalo")
    # El agente recibió la cancelación y el mensaje en el evento.
    last_user_msg = fake.seen_messages[-1][1]["content"]
    assert "CANCELADO" in last_user_msg
    assert "A-9" in last_user_msg
    assert run.status == "pending_close"
    assert run.summary == "listo tras el ajuste"
    assert any(s.kind == "user_message" for s in run.steps)
    actions = _audit_actions(db, run)
    assert "canceló el cierre del ciclo" in actions
    assert "escribió al ciclo" in actions


def test_message_rejected_while_running_and_pause_applies(db, monkeypatch):
    """A un ciclo trabajando no se le escribe: primero se detiene (paused) y entonces sí."""
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM([
        _FakeMsg(tool_calls=[_FakeToolCall(
            "solicitar_datos", {"peticiones": [{"key": "dato", "prompt": "el dato"}]},
        )]),
        # Respuesta al mensaje tras la pausa.
        _FakeMsg(tool_calls=[_FakeToolCall("finalizar_ciclo", {"resumen": "cerrado tras indicación"})]),
    ])
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, user)
    assert run.status == "waiting_input"

    # Estado running huérfano (réplica caída a mitad de avance, sin lease):
    # el mensaje se rechaza y la detención se aplica en el propio pause_run.
    run.status = "running"
    db.commit()
    with pytest.raises(RunStateError, match="detén el ciclo"):
        send_user_message(db, run, user, text="espera")
    run = pause_run(db, run, user)
    assert run.status == "paused"
    assert run.stop_requested is False
    assert "pidió detener el ciclo" in _audit_actions(db, run)

    # Detenido: ahora sí se le puede escribir, y el ciclo avanza.
    run = send_user_message(db, run, user, text="cambia el criterio y cierra")
    assert run.status == "pending_close"
    assert run.summary == "cerrado tras indicación"


def test_stop_requested_pauses_between_rounds(db, monkeypatch):
    """La bandera stop_requested detiene el bucle de avance entre rondas."""
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    db.commit()

    class StopAskingLLM(FakeLLM):
        """Primera ronda: nota sin control (el ciclo seguiría); entre medias,
        una persona pide parar — como haría POST /pause en otra petición."""

        def __init__(self, responses, session, agent_id):
            super().__init__(responses)
            self.session = session
            self.agent_id = agent_id
            self.flagged = False

        def __call__(self, messages, **kwargs):
            if not self.flagged:
                self.flagged = True
                self.session.query(AgentRun).filter(AgentRun.agent_id == self.agent_id).update(
                    {"stop_requested": True}, synchronize_session=False,
                )
                self.session.commit()
            return super().__call__(messages, **kwargs)

    fake = StopAskingLLM([_FakeMsg(content="sigo pensando")], db, agent.id)
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, user)
    assert run.status == "paused"
    assert run.stop_requested is False
    assert run.waiting_on == {"type": "paused"}
    # Solo hubo una llamada al LLM: la parada se aplicó antes de la segunda ronda.
    assert len(fake.seen_messages) == 1

    # Reanudar sin mensaje también es válido desde paused.
    fake2 = FakeLLM([_FakeMsg(tool_calls=[_FakeToolCall("finalizar_ciclo", {"resumen": "fin"})])])
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake2)
    run = resume_run(db, run, user)
    assert run.status == "pending_close"
    resume_msg = fake2.seen_messages[0][1]["content"]
    assert "reanuda" in resume_msg


def test_message_cancels_pending_approval(db, monkeypatch):
    """Escribir durante una aprobación pendiente la cancela (nada queda aprobado
    en falso); el agente decide si volver a pedirla."""
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag, "carlos")
    _mk_user(db, tag, "isabel")
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM([
        _FakeMsg(tool_calls=[_FakeToolCall(
            "solicitar_aprobacion", {"key": "vb", "titulo": "VB", "contexto": "revisa"},
        )]),
        # Tras el mensaje: la vuelve a pedir con el matiz de la persona.
        _FakeMsg(tool_calls=[_FakeToolCall(
            "solicitar_aprobacion", {"key": "vb", "titulo": "VB corregido", "contexto": "revisa de nuevo"},
        )]),
    ])
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, user)
    assert run.status == "waiting_approval"
    first = db.query(AgentRunApproval).filter(AgentRunApproval.run_id == run.id).one()

    run = send_user_message(db, run, user, text="el perímetro cambió, revisa antes de pedir el VB")
    db.refresh(first)
    assert first.status == "cancelled"
    # El evento avisó al agente de la cancelación.
    event_msg = fake.seen_messages[-1][1]["content"]
    assert "vb" in event_msg and "cancelado" in event_msg
    # Y el agente pidió una aprobación nueva.
    assert run.status == "waiting_approval"
    approvals = db.query(AgentRunApproval).filter(AgentRunApproval.run_id == run.id).all()
    assert {a.status for a in approvals} == {"cancelled", "pending"}


def test_message_with_files_travels_by_reference(db, monkeypatch):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag, "carlos")
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM([
        _FakeMsg(tool_calls=[_FakeToolCall(
            "solicitar_datos", {"peticiones": [{"key": "excel", "prompt": "el excel", "tipo": "fichero"}]},
        )]),
        _FakeMsg(tool_calls=[_FakeToolCall("finalizar_ciclo", {"resumen": "procesado"})]),
    ])
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, user)
    assert run.status == "waiting_input"

    run = send_user_message(
        db, run, user,
        text="te subo el excel con mis cambios",
        files=[{"filename": "stock.csv", "content_type": "text/csv", "content": b"a;b\n1;2\n"}],
    )
    # El fichero quedó registrado como aportación de la persona.
    rf = db.query(RunFile).filter(RunFile.run_id == run.id).one()
    assert rf.origin == "persona" and rf.kind == "aportacion"
    # Y viajó por referencia en el evento, con recordatorio de la petición pendiente.
    event_msg = fake.seen_messages[-1][1]["content"]
    assert rf.id in event_msg
    assert "excel" in event_msg  # clave pendiente recordada
    assert run.status == "pending_close"

    # Sobre un ciclo completado ya no se puede escribir.
    run = confirm_close(db, run, user)
    with pytest.raises(RunStateError, match="cerrado"):
        send_user_message(db, run, user, text="hola")
