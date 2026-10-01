"""Tareas programadas de los agentes: cron, activación, reserva única y ejecución en el inbox."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta

import pytest

from app.core.database import SessionLocal
from app.models.agent import Agent
from app.models.agent_schedule import AgentScheduleState
from app.services import scheduled_tasks as S


@pytest.fixture()
def db():
    s = SessionLocal()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


@pytest.fixture()
def agent(db):
    a = Agent(
        slug=f"prog-{uuid.uuid4().hex[:8]}", name="Agente programado", enabled=True,
        trigger_config={"programadas": [
            {"id": "TRG-A", "cron": "30 8 * * 1-5", "timezone": "Europe/Madrid", "tarea": "Clasificar correo", "activa": False},
        ]},
    )
    db.add(a)
    db.commit()
    yield a
    db.rollback()
    db.delete(db.get(Agent, a.id))
    db.commit()


def test_cron_y_descripcion():
    assert S.validate_cron(" 30  8 * * 1-5 ") == "30 8 * * 1-5"
    with pytest.raises(S.ScheduleError):
        S.validate_cron("cada día")
    with pytest.raises(S.ScheduleError):
        S.validate_cron("* * * *")
    assert S.describe_cron("30 8 * * 1-5") == "de lunes a viernes a las 08:30"
    assert S.describe_cron("0 9 2 * *") == "el día 2 de cada mes a las 09:00"
    # Lunes 5 de octubre de 2026, 07:00 UTC = 09:00 en Madrid (CEST) → la de las 08:30 locales ya pasó
    now = datetime(2026, 10, 5, 7, 0)
    assert S.previous_due("30 8 * * 1-5", "Europe/Madrid", now) == datetime(2026, 10, 5, 6, 30)
    assert S.next_due("30 8 * * 1-5", "Europe/Madrid", now) == datetime(2026, 10, 6, 6, 30)


def test_activar_no_recupera_lo_pasado(db, agent):
    t = S.update_task(db, agent.slug, "TRG-A", activa=True)
    assert t["activa"] and t["proxima"] and t["cuando"].startswith("de lunes a viernes")
    fired = []
    orig = S._submit
    S._submit = lambda *a: fired.append(a) or True
    try:
        assert S.fire_due_tasks(db) == 0
    finally:
        S._submit = orig
    assert fired == []


def test_dispara_una_sola_vez(db, agent, monkeypatch):
    S.update_task(db, agent.slug, "TRG-A", activa=True)
    st = db.query(AgentScheduleState).filter_by(agent_id=agent.id, trigger_id="TRG-A").one()
    st.last_fired_at = datetime.utcnow() - timedelta(days=3)  # la última ejecución fue hace días
    db.commit()
    fired = []
    monkeypatch.setattr(S, "_submit", lambda *a: fired.append(a) or True)
    now = datetime(2026, 10, 5, 7, 0)
    st.last_fired_at = datetime(2026, 10, 2, 6, 30)
    db.commit()
    assert S.fire_due_tasks(db, now) == 1
    assert S.fire_due_tasks(db, now) == 0  # misma hora programada: no se repite
    assert len(fired) == 1 and fired[0][3] == datetime(2026, 10, 5, 6, 30)
    # Otra réplica que intente reservar la misma hora pierde
    assert S._claim(db, str(agent.id), "TRG-A", datetime(2026, 10, 5, 6, 30)) is False


def test_no_recupera_ejecuciones_antiguas(db, agent, monkeypatch):
    S.update_task(db, agent.slug, "TRG-A", activa=True)
    st = db.query(AgentScheduleState).filter_by(agent_id=agent.id, trigger_id="TRG-A").one()
    st.last_fired_at = datetime(2026, 9, 1, 6, 30)
    db.commit()
    monkeypatch.setattr(S, "_submit", lambda *a: True)
    # 12:00 UTC: la de las 06:30 UTC queda a más de 6 h → se salta hasta la siguiente
    assert S.fire_due_tasks(db, datetime(2026, 10, 5, 13, 0)) == 0


def test_crear_editar_y_borrar(db, agent):
    t = S.create_task(db, agent.slug, "0 9 * * 1", "Revisión semanal")
    assert not t["activa"] and t["id"].startswith("TRG-")
    t2 = S.update_task(db, agent.slug, t["id"], cron="15 10 * * 1", tarea="Revisión semanal ampliada")
    assert t2["cron"] == "15 10 * * 1" and t2["tarea"] == "Revisión semanal ampliada"
    with pytest.raises(S.ScheduleError):
        S.update_task(db, agent.slug, t["id"], cron="mal")
    S.delete_task(db, agent.slug, t["id"])
    assert all(x["id"] != t["id"] for x in S.list_tasks(db))


def test_ejecucion_abre_consulta_en_inbox(db, agent, monkeypatch):
    from app.core.tenancy import require_tenant_id
    from app.models.conversation import ConversationSession
    from tests.test_agents_crud import _make_user

    user = _make_user(db, f"resp-{uuid.uuid4().hex[:6]}@example.com")
    agent.owner_user_id = user.id
    db.commit()
    captured = {}

    def fake_send(db_, session, user_, text, files=None):
        captured["text"] = text
        captured["user"] = user_.id
        return None, None, session

    monkeypatch.setattr("app.services.inbox_service.send_message", fake_send)
    S._execute(require_tenant_id(), str(agent.id), "TRG-A", datetime(2026, 10, 5, 6, 30))
    st = db.query(AgentScheduleState).filter_by(agent_id=agent.id, trigger_id="TRG-A").one()
    db.refresh(st)
    assert st.last_status == "ok" and st.last_session_id
    assert "[Tarea programada TRG-A · 05/10/2026 08:30]" in captured["text"]
    assert captured["user"] == user.id
    sess = db.get(ConversationSession, st.last_session_id)
    assert sess is not None and sess.user_id == user.id
    db.delete(sess)
    db.commit()


def test_sin_responsable_queda_en_error(db, agent):
    from app.core.tenancy import require_tenant_id
    from app.core.tenancy import system_scope
    from app.models.tenant import Tenant

    tid = require_tenant_id()
    with system_scope():
        t = db.get(Tenant, tid)
        prev = t.owner_user_id
        t.owner_user_id = None
        db.commit()
    try:
        S._execute(tid, str(agent.id), "TRG-A", datetime.utcnow())
        st = db.query(AgentScheduleState).filter_by(agent_id=agent.id, trigger_id="TRG-A").one()
        db.refresh(st)
        assert st.last_status == "error" and "responsable" in (st.last_error or "")
    finally:
        with system_scope():
            db.get(Tenant, tid).owner_user_id = prev
            db.commit()


def test_error_del_agente_queda_registrado(db, agent, monkeypatch):
    from app.core.tenancy import require_tenant_id
    from tests.test_agents_crud import _make_user

    user = _make_user(db, f"resp-{uuid.uuid4().hex[:6]}@example.com")
    agent.owner_user_id = user.id
    db.commit()

    def failing(db_, agent_, task, due):
        raise S.TaskRunError("00000000-0000-0000-0000-000000000001", "motor no disponible")

    monkeypatch.setattr(S, "run_task_now", failing)
    S._execute(require_tenant_id(), str(agent.id), "TRG-A", datetime.utcnow())
    st = db.query(AgentScheduleState).filter_by(agent_id=agent.id, trigger_id="TRG-A").one()
    db.refresh(st)
    assert st.last_status == "error" and st.last_error == "motor no disponible"
    assert str(st.last_session_id) == "00000000-0000-0000-0000-000000000001" and st.last_run_at
