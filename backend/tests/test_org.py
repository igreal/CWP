"""Organigrama híbrido, procesos y gap de IA."""
from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.core.page_permissions import PAGE_DEF_BY_VIEW_ID
from app.core.system_role_permissions import system_role_permission_names
from app.models.agent import Agent
from app.models.org import OrgUnit
from app.services import org_service as svc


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


def _suffix() -> str:
    return uuid4().hex[:8]


def _agent(db: Session, name: str = "DW test") -> Agent:
    agent = Agent(
        slug=f"dw_{_suffix()}", name=name, type="own", mode="reactive", status="prototipo",
        alcance=[], reglas=[], response_config={}, routing_users=[],
    )
    db.add(agent)
    db.commit()
    return agent


# ─── gap ───


def test_evaluate_item_statuses():
    assert svc.evaluate_item(dara=None, current=0, target=3, agent_id=None)["status"] == "sin_clasificar"
    ev = svc.evaluate_item(dara="delegar", current=1, target=4, agent_id=None)
    assert ev["gap"] == 3 and ev["status"] == "con_gap" and ev["needs_dw"] is True
    ev = svc.evaluate_item(dara="delegar", current=4, target=4, agent_id="x")
    assert ev["gap"] == 0 and ev["status"] == "en_objetivo" and ev["needs_dw"] is False
    ev = svc.evaluate_item(dara="abandonar", current=0, target=5, agent_id=None)
    assert ev["gap"] == 0 and ev["status"] == "abandonar"
    # «mantener» con copiloto objetivo también es gap
    assert svc.evaluate_item(dara="mantener", current=0, target=1, agent_id=None)["gap"] == 1
    # automatizar no exige digital worker
    assert svc.evaluate_item(dara="automatizar", current=0, target=5, agent_id=None)["needs_dw"] is False
    # niveles fuera de rango se acotan
    assert svc.evaluate_item(dara="delegar", current=-3, target=9, agent_id="x")["gap"] == 5


def test_aggregate_progress_and_levels():
    evals = [
        svc.evaluate_item(dara="delegar", current=2, target=4, agent_id="a"),
        svc.evaluate_item(dara="delegar", current=4, target=4, agent_id="a"),
        svc.evaluate_item(dara="abandonar", current=0, target=0, agent_id=None),
        svc.evaluate_item(dara=None, current=0, target=0, agent_id=None),
    ]
    agg = svc.aggregate(evals)
    assert agg["items"] == 4
    assert agg["sin_clasificar"] == 1
    assert agg["a_abandonar"] == 1
    assert agg["con_gap"] == 1 and agg["en_objetivo"] == 1
    assert agg["avance_pct"] == 75  # (2+4)/(4+4)
    assert agg["nivel_actual"] == 3.0 and agg["nivel_objetivo"] == 4.0
    assert agg["con_ia_actual"] == 2
    assert svc.aggregate([])["avance_pct"] is None


# ─── organigrama ───


def test_chart_with_person_agents_and_rule_1(db: Session):
    s = _suffix()
    unit = svc.create_unit(db, {"slug": f"u-{s}", "name": "Unidad", "kind": "area"})
    boss = svc.create_position(db, {"code": f"b-{s}", "title": "Jefe", "unit_id": unit.id, "responsibilities": []})
    assert boss.code == f"B-{s}".upper()
    dw = _agent(db, "DW con responsable")
    orphan = _agent(db, "DW huérfano")
    pos = svc.create_position(
        db,
        {
            "code": f"t-{s}",
            "title": "Técnico",
            "unit_id": unit.id,
            "reports_to_id": boss.id,
            "responsibilities": [
                {"text": "Registrar facturas", "dara": "delegar", "current_level": 1, "target_level": 4, "agent_id": dw.id},
                {"text": "Reclamar documentos", "dara": "delegar", "current_level": 0, "target_level": 3},
            ],
            "competencies": ["  Contabilidad ", ""],
        },
    )
    assert pos.competencies == ["Contabilidad"]
    assert all(r["id"] for r in pos.responsibilities)
    person = svc.create_person(
        db,
        {"full_name": "Ana", "position_id": pos.id, "agents": [
            {"agent_id": dw.id, "relation": "usa"}, {"agent_id": dw.id, "relation": "responsable"},
        ]},
    )
    assert [(l.agent_id, l.relation) for l in person.agent_links] == [(dw.id, "responsable")]

    chart = svc.build_chart(db)
    p = next(x for x in chart["positions"] if x["id"] == pos.id)
    assert p["people"][0]["agents"][0]["id"] == dw.id
    assert p["metrics"]["dw_por_construir"] == 1
    assert p["responsibilities"][0]["agent"]["name"] == "DW con responsable"
    u = next(x for x in chart["units"] if x["id"] == unit.id)
    assert u["personas"] == 1 and u["digital_workers"] == 1
    rules = {(a["rule"], a["ref"]["id"]) for a in chart["alerts"]}
    assert ("cwm_r1", orphan.id) in rules
    assert ("cwm_r1", dw.id) not in rules
    assert ("vacante", boss.id) in rules


def test_hierarchy_cycles_rejected(db: Session):
    s = _suffix()
    a = svc.create_position(db, {"code": f"a-{s}", "title": "A"})
    b = svc.create_position(db, {"code": f"bb-{s}", "title": "B", "reports_to_id": a.id})
    with pytest.raises(HTTPException) as exc:
        svc.update_position(db, a.id, {"reports_to_id": b.id})
    assert exc.value.status_code == 400
    u1 = svc.create_unit(db, {"slug": f"u1-{s}", "name": "U1"})
    u2 = svc.create_unit(db, {"slug": f"u2-{s}", "name": "U2", "parent_id": u1.id})
    with pytest.raises(HTTPException):
        svc.update_unit(db, u1.id, {"parent_id": u2.id})


def test_delete_position_reparents_and_frees_people(db: Session):
    s = _suffix()
    top = svc.create_position(db, {"code": f"top-{s}", "title": "Top"})
    mid = svc.create_position(db, {"code": f"mid-{s}", "title": "Mid", "reports_to_id": top.id})
    low = svc.create_position(db, {"code": f"low-{s}", "title": "Low", "reports_to_id": mid.id})
    person = svc.create_person(db, {"full_name": "Luis", "position_id": mid.id})
    svc.delete_position(db, mid.id)
    db.expire_all()
    assert db.get(type(low), low.id).reports_to_id == top.id
    assert db.get(type(person), person.id).position_id is None


def test_delete_unit_with_positions_refused(db: Session):
    s = _suffix()
    unit = svc.create_unit(db, {"slug": f"del-{s}", "name": "Del"})
    svc.create_position(db, {"code": f"p-{s}", "title": "P", "unit_id": unit.id})
    with pytest.raises(HTTPException):
        svc.delete_unit(db, unit.id)


def test_unknown_agent_rejected(db: Session):
    with pytest.raises(HTTPException) as exc:
        svc.create_position(
            db,
            {"code": f"x-{_suffix()}", "title": "X", "responsibilities": [
                {"text": "t", "dara": "delegar", "agent_id": "00000000-0000-0000-0000-000000000000"}
            ]},
        )
    assert exc.value.status_code == 400


# ─── procesos ───


def _process_payload(s: str, agent_id: str) -> dict:
    return {
        "code": f"PX-{s}",
        "name": "Proceso de prueba",
        "status": "activo",
        "lanes": [
            {"key": "persona", "name": "Técnico", "kind": "humano"},
            {"key": "dw", "name": "DW", "kind": "agente", "agent_id": agent_id},
            {"key": "cliente", "name": "Cliente", "kind": "externo"},
        ],
        "steps": [
            {"key": "inicio", "name": "Inicio", "kind": "inicio", "lane_key": "cliente"},
            {"key": "t1", "name": "Registrar", "kind": "tarea", "lane_key": "dw", "dara": "delegar", "current_level": 2, "target_level": 4, "agent_id": agent_id},
            {"key": "d1", "name": "¿Cuadra?", "kind": "decision", "lane_key": "dw", "dara": "delegar", "current_level": 2, "target_level": 3,
             "next": [{"to": "a1", "label": "No"}, {"to": "fin", "label": "Sí"}]},
            {"key": "a1", "name": "Aprobar ajuste", "kind": "aprobacion", "lane_key": "dw", "dara": "mantener"},
            {"key": "e1", "name": "Esperar", "kind": "espera", "lane_key": "cliente", "dara": "automatizar", "target_level": 4},
            {"key": "t2", "name": "Reclamar", "kind": "tarea", "lane_key": "persona", "dara": "delegar", "target_level": 3},
            {"key": "fin", "name": "Fin", "kind": "fin", "lane_key": "persona"},
        ],
    }


def test_process_crud_metrics_and_alerts(db: Session):
    s = _suffix()
    dw = _agent(db)
    out = svc.create_process(db, _process_payload(s, dw.id))
    assert out["flow"]["pasos"] == 7
    assert out["flow"]["aprobaciones"] == 1 and out["flow"]["esperas"] == 1
    # inicio y fin no cuentan como trabajo
    assert out["metrics"]["items"] == 5
    assert out["metrics"]["dw_por_construir"] == 1
    edges = {(e["from"], e["to"]) for e in out["edges"]}
    assert ("d1", "a1") in edges and ("d1", "fin") in edges and ("d1", "e1") not in edges
    assert ("a1", "e1") in edges  # sin enlaces explícitos: siguiente en orden
    assert not any(e["from"] == "fin" for e in out["edges"])
    rules = {a["rule"] for a in out["alerts"]}
    assert "cwm_aprobacion_humana" in rules  # aprobación en carril de agente
    assert "sin_dueno" in rules
    assert "dw_por_construir" in rules
    assert out["flow"]["traspasos_humano_agente"] >= 0

    payload = _process_payload(s, dw.id)
    payload["steps"][3]["lane_key"] = "persona"
    payload["name"] = "Proceso renombrado"
    updated = svc.update_process(db, out["id"], payload)
    assert updated["name"] == "Proceso renombrado"
    assert "cwm_aprobacion_humana" not in {a["rule"] for a in updated["alerts"]}
    assert len(updated["steps"]) == 7

    listed = [p for p in svc.list_processes(db) if p["id"] == out["id"]]
    assert listed and "steps" not in listed[0]
    svc.delete_process(db, out["id"])
    with pytest.raises(HTTPException):
        svc.get_process(db, out["id"])


@pytest.mark.parametrize(
    "mutate,msg",
    [
        (lambda p: p["steps"].append(dict(p["steps"][1])), "misma clave"),
        (lambda p: p["steps"][1].update(lane_key="nope"), "carril inexistente"),
        (lambda p: p["steps"][1].update(next=[{"to": "zzz"}]), "no existe"),
        (lambda p: p["lanes"].append(dict(p["lanes"][0])), "carriles"),
    ],
)
def test_process_validation(db: Session, mutate, msg):
    dw = _agent(db)
    payload = _process_payload(_suffix(), dw.id)
    mutate(payload)
    with pytest.raises(HTTPException) as exc:
        svc.create_process(db, payload)
    assert msg in exc.value.detail


def test_dara_honesty_alert(db: Session):
    dw = _agent(db)
    payload = _process_payload(_suffix(), dw.id)
    for i in range(6):
        payload["steps"].insert(1, {"key": f"x{i}", "name": f"T{i}", "kind": "tarea", "lane_key": "persona", "dara": "delegar", "target_level": 3, "agent_id": dw.id})
    out = svc.create_process(db, payload)
    assert "cwm_dara_honestidad" in {a["rule"] for a in out["alerts"]}


def test_overview_combines_positions_and_processes(db: Session):
    ov = svc.build_overview(db)
    assert ov["global"]["items"] == ov["puestos"]["items"] + ov["procesos"]["items"]
    assert set(svc.meta()) >= {"levels", "dara", "step_kinds", "lane_kinds"}


# ─── permisos ───


def test_pages_registered_and_roles():
    assert PAGE_DEF_BY_VIEW_ID["organigrama"].section == "organizacion"
    assert PAGE_DEF_BY_VIEW_ID["procesos"].section == "organizacion"
    assert "EDIT_PAGE_ORGANIGRAMA" in system_role_permission_names("admin")
    assert "VIEW_PAGE_PROCESOS" in system_role_permission_names("operador")
    assert "EDIT_PAGE_PROCESOS" not in system_role_permission_names("operador")
    assert "VIEW_PAGE_ORGANIGRAMA" in system_role_permission_names("auditor")


def test_seed_is_idempotent(db: Session):
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "scripts" / "seed_org_gestoria.py"
    spec = importlib.util.spec_from_file_location("seed_org_gestoria", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.main()
    before = db.query(OrgUnit).count()
    mod.main()
    assert db.query(OrgUnit).count() == before
