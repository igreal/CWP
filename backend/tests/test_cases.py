"""Orquestación: expedientes, delegación entre agentes y personas, revisión en sombra y guardarraíles."""
from __future__ import annotations

import json
import uuid

import pytest

from app.core.database import SessionLocal
from app.core.tenancy import require_tenant_id
from app.models.agent import Agent
from app.models.case import Case, CaseStep
from app.services import case_service as CS
from app.services import case_tools as CT


@pytest.fixture()
def db():
    s = SessionLocal()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


def _user(db, tag):
    from tests.test_agents_crud import _make_user

    return _make_user(db, f"{tag}-{uuid.uuid4().hex[:6]}@example.com")


@pytest.fixture()
def world(db):
    """Dos agentes (A coordina, B ejecuta) con responsables, y un puesto humano con su persona."""
    from app.models.org import OrgPerson, OrgPosition

    tag = uuid.uuid4().hex[:4].upper()
    boss, tech, owner = _user(db, "jefa"), _user(db, "tecnico"), _user(db, "resp")
    a = Agent(slug=f"a-{tag.lower()}", name=f"ZA-{tag[:2]}1 Coordinador", enabled=True, owner_user_id=boss.id)
    b = Agent(slug=f"b-{tag.lower()}", name=f"ZB-{tag[:2]}2 Incidencias", enabled=True, owner_user_id=boss.id)
    pos = OrgPosition(code=f"HUM-{tag}", title=f"Mantenimiento {tag}")
    db.add_all([a, b, pos])
    db.flush()
    person = OrgPerson(full_name="Técnico", position_id=pos.id, user_id=tech.id)
    db.add(person)
    db.commit()
    yield {"a": a, "b": b, "pos": pos, "boss": boss, "tech": tech, "owner": owner}
    db.rollback()
    for c in db.query(Case).filter(Case.owner_user_id == owner.id).all():
        db.delete(c)
    db.commit()
    from app.services.agent_catalog_service import delete_agent

    for o in (person, pos):
        db.delete(db.merge(o))
    db.commit()
    for ag in (a, b):
        delete_agent(db, db.merge(ag))


def _code(agent):
    return agent.name.split()[0]


def test_crear_y_delegar_con_revision(db, world, monkeypatch):
    a, b, pos, owner, boss = world["a"], world["b"], world["pos"], world["owner"], world["boss"]
    case = CS.create_case(db, title="Gotera en el portal", destination=_code(a), request="Gestiona la gotera",
                          expected="Incidencia resuelta", owner_user=owner, created_by_user=owner)
    db.commit()
    root = CS._steps(db, case)[0]
    assert case.code.startswith("EXP-") and root.status == "pendiente" and root.review_required
    assert str(root.reviewer_user_id) == str(boss.id)

    # El agente A delega en B y termina; luego B entrega; se revisa; A retoma y entrega.
    calls = []

    def fake_send(db_, session, user, text, files=None):
        step = CT.current_step(db_, str(session.id))
        agent = db_.get(Agent, step.assignee_agent_id)
        calls.append((agent.slug, text))
        if agent.id == a.id and "Resultados de los encargos" not in text:
            r = json.loads(CT.execute_case_tool(db_, CT.T_DELEGAR, {"destino": _code(b), "tarea": "Abre incidencia",
                                                                 "entregable": "Nº de incidencia"},
                                                agent=agent, user=user, session_id=str(session.id)))
            assert r["ok"], r
        elif agent.id == b.id:
            r = json.loads(CT.execute_case_tool(db_, CT.T_ENTREGAR, {"resultado": "INC-77 abierta"},
                                                agent=agent, user=user, session_id=str(session.id)))
            assert r["ok"] and "revisión" in r["estado"]
        else:
            assert "INC-77" in text
            CT.execute_case_tool(db_, CT.T_ENTREGAR, {"resultado": "Gotera en curso con INC-77"},
                                 agent=agent, user=user, session_id=str(session.id))
        return None, type("M", (), {"content_html": ""})(), session

    monkeypatch.setattr("app.services.inbox_service.send_message", fake_send)

    def run_all():
        for s in db.query(CaseStep).filter(CaseStep.case_id == case.id, CaseStep.status == "pendiente").all():
            if s.assignee_agent_id and CS._claim(db, str(s.id)):
                CS.run_step(db, db.get(CaseStep, s.id))

    run_all()  # A delega
    db.refresh(root)
    assert root.status == "esperando"
    run_all()  # B entrega → en revisión
    child = db.query(CaseStep).filter(CaseStep.parent_step_id == root.id).one()
    assert child.status == "en_revision" and child.depth == 1
    assert [s.id for s in CS.my_queue(db, boss)] == [child.id]
    db.refresh(case)
    assert case.status == "esperando"
    CS.review_step(db, child, boss, "aprobado")
    db.commit()
    db.refresh(root)
    assert root.status == "pendiente"
    run_all()  # A retoma con el resultado y entrega
    db.refresh(root)
    assert root.status == "en_revision"
    CS.review_step(db, root, boss, "corregido", corrected="Gotera reparada (INC-77)")
    db.commit()
    db.refresh(case)
    assert case.status == "resuelto" and case.result == "Gotera reparada (INC-77)"
    kinds = [e.kind for e in case.events]
    assert kinds[:2] == ["creado", "asignado"] and "delegado" in kinds and "retoma" in kinds and kinds[-1] == "cerrado"
    assert [c[0] for c in calls] == [a.slug, b.slug, a.slug]


def test_paso_humano_y_bandeja(db, world):
    pos, tech, owner = world["pos"], world["tech"], world["owner"]
    case = CS.create_case(db, title="Revisar ascensor", destination=pos.code, request="Mira el ascensor",
                          owner_user=owner, created_by_user=owner)
    db.commit()
    step = CS._steps(db, case)[0]
    assert step.assignee_position_id and not step.assignee_agent_id
    assert [s.id for s in CS.my_queue(db, tech)] == [step.id]
    assert CS.can_see(db, case, tech)
    assert case.status == "esperando"
    CS.complete_step(db, step, "Revisado: correcto", user=tech)
    db.commit()
    db.refresh(case)
    assert case.status == "resuelto"


def test_guardarrailes(db, world):
    a, b, owner = world["a"], world["b"], world["owner"]
    case = CS.create_case(db, title="Bucle", destination=_code(a), request="x", owner_user=owner, created_by_user=owner)
    root = CS._steps(db, case)[0]
    root.status = "en_curso"
    with pytest.raises(CS.CaseError, match="sí mismo"):
        CS.add_step(db, case, root, _code(a), "y", requested_by_agent=a)
    child = CS.add_step(db, case, root, _code(b), "y", requested_by_agent=a)
    child.status = "en_curso"
    with pytest.raises(CS.CaseError, match="bucle"):
        CS.add_step(db, case, child, _code(a), "z", requested_by_agent=b)
    with pytest.raises(CS.CaseError, match="No conozco"):
        CS.add_step(db, case, child, "XX-999", "z", requested_by_agent=b)
    # profundidad
    s = child
    for _ in range(CS.MAX_DEPTH - 1):
        s = CS.add_step(db, case, s, world["pos"].code, "más", requested_by_agent=b)
    with pytest.raises(CS.CaseError, match="Límite de delegación"):
        CS.add_step(db, case, s, world["pos"].code, "demasiado", requested_by_agent=b)
    db.rollback()


def test_entregar_con_delegados_abiertos_se_rechaza(db, world):
    a, b, owner = world["a"], world["b"], world["owner"]
    case = CS.create_case(db, title="Orden", destination=_code(a), request="x", owner_user=owner, created_by_user=owner)
    root = CS._steps(db, case)[0]
    root.status = "en_curso"
    from app.models.conversation import ConversationSession
    from app.services.inbox_helpers import new_correlation_id

    sess = ConversationSession(correlation_id=new_correlation_id(), user_id=owner.id, agent_id=a.id, status="new")
    db.add(sess)
    db.flush()
    root.session_id = sess.id
    db.commit()
    r = json.loads(CT.execute_case_tool(db, CT.T_DELEGAR, {"destino": _code(b), "tarea": "t", "entregable": "e"},
                                        agent=a, user=owner, session_id=str(sess.id)))
    assert r["ok"]
    db.refresh(root)
    root.status = "en_curso"  # simulamos que el agente sigue en el mismo turno
    db.commit()
    r = json.loads(CT.execute_case_tool(db, CT.T_ENTREGAR, {"resultado": "ya"}, agent=a, user=owner,
                                        session_id=str(sess.id)))
    assert not r["ok"] and "sin terminar" in r["error"]
    db.delete(db.get(Case, case.id))
    db.commit()
    db.delete(db.get(ConversationSession, sess.id))
    db.commit()


def test_delegar_fuera_de_expediente_abre_uno(db, world):
    a, b, owner = world["a"], world["b"], world["owner"]
    r = json.loads(CT.execute_case_tool(db, CT.T_DELEGAR, {"destino": _code(b), "tarea": "Llama al fontanero",
                                                           "entregable": "Cita"}, agent=a, user=owner, session_id=None))
    assert r["ok"] and r["expediente"].startswith("EXP-")
    c = db.query(Case).filter(Case.code == r["expediente"]).one()
    assert c.origin_kind == "agente" and str(c.owner_user_id) == str(owner.id)


def test_presupuesto_y_fallos_escalan(db, world, monkeypatch):
    a, owner = world["a"], world["owner"]
    case = CS.create_case(db, title="Caro", destination=_code(a), request="x", owner_user=owner,
                          created_by_user=owner, token_budget=100)
    case.tokens_used = 150
    db.commit()
    monkeypatch.setattr(CS, "_submit", lambda *a_: True)
    assert CS.dispatch_pending(db) == 0
    step = CS._steps(db, case)[0]
    db.refresh(step)
    assert step.status == "rechazado" and "Presupuesto" in (step.error or "")
    assert any(e.kind == "escalado" for e in case.events)
    db.refresh(case)
    assert case.status == "esperando"


def test_devolver_con_nota(db, world):
    a, owner, boss = world["a"], world["owner"], world["boss"]
    case = CS.create_case(db, title="Carta", destination=_code(a), request="Redacta", owner_user=owner, created_by_user=owner)
    step = CS._steps(db, case)[0]
    step.status = "en_curso"
    CS.complete_step(db, step, "Borrador 1", agent=a)
    with pytest.raises(CS.CaseError):
        CS.review_step(db, step, boss, "devuelto")
    CS.review_step(db, step, boss, "devuelto", "Más formal")
    assert step.status == "pendiente"
    assert "Más formal" in CS.step_prompt(db, case, step)
    db.commit()


def test_fallo_del_modelo_reintenta_y_escala(db, world, monkeypatch):
    from app.models.audit_event import AuditEvent

    a, owner = world["a"], world["owner"]
    case = CS.create_case(db, title="Sin IA", destination=_code(a), request="x", owner_user=owner, created_by_user=owner)
    db.commit()

    def failing_send(db_, session, user, text, files=None):
        db_.add(AuditEvent(correlation_id=session.correlation_id, actor_type="agent", actor_label="A",
                           action="consulta · motor no disponible", detail="Modelo de IA no disponible",
                           result="Error", session_id=session.id))
        db_.commit()
        return None, type("M", (), {"content_html": "<p>error</p>"})(), session

    monkeypatch.setattr("app.services.inbox_service.send_message", failing_send)
    step = CS._steps(db, case)[0]
    for _ in range(CS.MAX_ATTEMPTS):
        assert CS._claim(db, str(step.id))
        CS._execute(require_tenant_id(), str(step.id))
        db.refresh(step)
    assert step.status == "rechazado" and "no disponible" in (step.error or "")
    db.refresh(case)
    assert case.status == "esperando" and any(e.kind == "escalado" for e in case.events)
    assert not step.result or "error" not in step.result.lower() or "No se pudo completar" in step.result


def test_metricas_de_revision(db, world):
    a, owner, boss = world["a"], world["owner"], world["boss"]
    for decision in ("aprobado", "aprobado", "corregido"):
        case = CS.create_case(db, title="M", destination=_code(a), request="x", owner_user=owner, created_by_user=owner)
        s = CS._steps(db, case)[0]
        s.status = "en_curso"
        CS.complete_step(db, s, "r", agent=a)
        CS.review_step(db, s, boss, decision, corrected="r2" if decision == "corregido" else None)
    db.commit()
    row = next(r for r in CS.review_metrics(db) if r["slug"] == a.slug)
    assert (row["revisados"], row["aprobados"], row["corregidos"]) == (3, 2, 1) and row["aceptacion"] == 0.667
