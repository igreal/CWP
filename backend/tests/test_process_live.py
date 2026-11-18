"""Procesos en vivo: instancias del seguimiento, trabajo de los agentes y bloqueos sobre el mapa."""
from __future__ import annotations

import importlib.util
import uuid
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.models.agent import Agent
from app.models.agent_bus import AgentNotice, BusMessage
from app.models.agent_run import AgentRun
from app.models.org import OrgProcess
from app.models.role import Role
from app.services import org_package_loader as L
from app.services import process_live as PL

KIT = Path(__file__).resolve().parents[2] / "paquetes" / "subacuatico-afiliados"
needs_kit = pytest.mark.skipif(not (KIT / "cwp_load.py").exists(), reason="kit de Subacuático no disponible")


def test_place_instances_por_estado_y_responsable():
    class S:
        def __init__(self, key, lane):
            self.key, self.lane_key = key, lane

    steps = [S("p03", "dw-08"), S("p04", "dw-03"), S("p05", "dw-04"), S("p06", "dw-05")]
    lane_actor = {"dw-08": "DW-08", "dw-03": "DW-03", "dw-04": "DW-04", "dw-05": "DW-05"}
    cfg = {"id": "ID", "estado": "Estado", "responsable": "Responsable actual", "actualizado": "Última actualización",
           "estados": {"Planificado": ["p03", "p04", "p05"], "Devuelto": ["p04", "p05"], "Pendiente de Revisión": ["p06"],
                       "Publicado": ["p06"]},
           "terminales": {"Publicado": "hecho"}, "retrabajo": ["Devuelto"], "bloqueo_horas": 48, "zona": "UTC"}
    now = datetime(2026, 10, 14, 12, 0)
    recs = [
        {"ID": "SUB-2026-0001", "Estado": "Planificado", "Responsable actual": "DW-03", "Última actualización": "2026-10-14 10:00"},
        {"ID": "SUB-2026-0002", "Estado": "planificado", "Responsable actual": "", "Última actualización": "2026-10-10 10:00"},
        {"ID": "SUB-2026-0003", "Estado": "Devuelto", "Responsable actual": "DW-04"},
        {"ID": "SUB-2026-0004", "Estado": "Publicado"},
        {"ID": "SUB-2026-0005", "Estado": "Raro"},
        {"ID": "", "Estado": "Planificado"},
    ]
    out = {i["ref"]: i for i in PL.place_instances(recs, cfg, steps, lane_actor, now)}
    assert out["SUB-2026-0001"]["paso"] == "p04" and out["SUB-2026-0001"]["fase"] == "pendiente"
    assert out["SUB-2026-0002"]["paso"] == "p03" and out["SUB-2026-0002"]["fase"] == "bloqueado"  # 98 h sin cambios
    assert out["SUB-2026-0003"]["paso"] == "p05" and out["SUB-2026-0003"]["fase"] == "bloqueado"
    assert out["SUB-2026-0004"]["fase"] == "hecho"
    assert out["SUB-2026-0005"]["paso"] is None and "sin paso" in out["SUB-2026-0005"]["motivo"]
    assert len(out) == 5


@needs_kit
def test_live_subacuatico(monkeypatch):
    Base.metadata.create_all(bind=engine)
    spec = importlib.util.spec_from_file_location("cwp_load_sub_live", KIT / "cwp_load.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cfg = mod.cargar_config(str(KIT / "config.yaml"))
    paq = mod.Paquete(KIT / "paquete", cfg)
    bundle = paq.bundle()
    plan = L.build_plan(paq, bundle, cfg)
    db: Session = SessionLocal()
    try:
        if db.query(Role).filter(Role.name == "operador").first() is None:
            db.add(Role(name="operador", is_system=True))
            db.flush()
        L.wipe(db, plan)
        L.insert(db, plan)
        proc = db.query(OrgProcess).filter(OrgProcess.code == "SOP-01").one()
        assert proc.tracking["fuente"]["tool"] == "sheets_consultar"
        steps = {s.key: s for s in proc.steps}
        assert "sk-redactar-articulo-largo" in steps["p04"].skills and steps["p08"].skills is None

        dw03 = db.query(Agent).filter(Agent.slug == "dw-03-redactor").one()
        dw05 = db.query(Agent).filter(Agent.slug == "dw-05-responsable-calidad").one()
        dw06 = db.query(Agent).filter(Agent.slug == "dw-06-responsable-publicacion").one()
        tag = uuid.uuid4().hex[:6]
        db.add_all([
            AgentRun(agent_id=dw03.id, correlation_id=f"live-{tag}", status="running", summary="Redacta SUB-2026-0001"),
            AgentRun(agent_id=dw06.id, correlation_id=f"live2-{tag}", status="waiting_approval",
                     summary="Programar SUB-2026-0007"),
            BusMessage(code=f"MSG-{tag}", channel="revision", sender_kind="agente", sender_ref="dw-04-disenador-video",
                       sender_label="DW-04", kind="evento", subject="SUB-2026-0002 · Pendiente de Revisión · Máscaras",
                       body="Lista", thread_id=f"t-{tag}", status="retenido", held_reason="por una persona",
                       deliveries=[{"agente": "dw-05-responsable-calidad", "estado": "pendiente"}], history=[]),
            AgentNotice(agent_id=dw05.id, kind="problema", title="SUB-2026-0002 sin vídeo", severity="alta"),
        ])
        db.flush()
        recs = [
            {"ID": "SUB-2026-0001", "Título propuesto": "Ordenadores", "Estado": "Planificado", "Responsable actual": "DW-03",
             "Última actualización": datetime.now().strftime("%Y-%m-%d %H:%M")},
            {"ID": "SUB-2026-0002", "Título propuesto": "Máscaras", "Estado": "Pendiente de Revisión", "Responsable actual": "DW-05",
             "Última actualización": datetime.now().strftime("%Y-%m-%d %H:%M")},
            {"ID": "SUB-2026-0007", "Título propuesto": "Mar Rojo", "Estado": "Revisado", "Responsable actual": "DW-06",
             "Última actualización": datetime.now().strftime("%Y-%m-%d %H:%M")},
            {"ID": "SUB-2026-0009", "Título propuesto": "Mantas", "Estado": "Publicado",
             "Última actualización": datetime.now().strftime("%Y-%m-%d %H:%M")},
        ]
        monkeypatch.setattr(PL, "_read_tracking_source", lambda db_, p, r: {
            "configurado": True, "ok": True, "fuente": "mcp-sheets · sheets_consultar", "registros": recs})
        monkeypatch.setattr("app.services.inbox_helpers.agent_accessible_by_user", lambda a, u, d: True)
        from tests.test_agents_crud import _make_user

        user = _make_user(db, f"live-{tag}@example.com")
        out = PL.build_live(db, user, proc.id)
        p = out["pasos"]
        inst = {i["ref"]: i for i in out["instancias"]}
        assert inst["SUB-2026-0001"]["paso"] == "p04" and inst["SUB-2026-0001"]["fase"] == "en_ejecucion"
        assert p["p04"]["estado"] == "en_ejecucion" and p["p04"]["agente"]["slug"] == "dw-03-redactor"
        assert p["p06"]["estado"] == "bloqueado" and p["p06"]["contadores"]["bloqueadas"] >= 2
        assert inst["SUB-2026-0007"]["paso"] == "p09" and p["p09"]["estado"] == "bloqueado"
        # El paso humano de aprobación (HUM-04) ve la espera de DW-06, al que supervisa
        assert any(b["origen"] == "persona" for b in p["p08"]["bloqueos"])
        assert inst["SUB-2026-0009"]["fase"] == "hecho" and p["p01"]["contadores"]["instancias_pasadas"] >= 1
        assert out["totales"]["instancias_activas"] == 3 and out["totales"]["cuello_de_botella"] in p
        assert out["seguimiento"]["ok"] and out["seguimiento"]["total"] == 4

        # Sin seguimiento: instancias deducidas de las referencias del trabajo
        monkeypatch.setattr(PL, "_read_tracking_source", lambda db_, p, r: {"configurado": False})
        proc.tracking = None
        out2 = PL.build_live(db, user, proc.id)
        refs = {i["ref"]: i for i in out2["instancias"]}
        assert refs["SUB-2026-0001"]["paso"] == "p04" and refs["SUB-2026-0002"]["fase"] == "bloqueado"
    finally:
        db.rollback()
        db.close()


def test_api_proceso_conserva_skills_y_seguimiento():
    from app.services import org_service as svc

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        code = f"T{uuid.uuid4().hex[:6]}".upper()
        data = {"code": code, "name": "Prueba", "status": "activo", "lanes": [], "tracking": {"fuente": {"mcp": "x", "tool": "y"}},
                "steps": [{"key": "inicio", "name": "Inicio", "kind": "inicio", "next": [], "tools": []},
                          {"key": "a", "name": "A", "kind": "tarea", "next": [], "tools": [], "skills": ["sk-uno"]},
                          {"key": "fin", "name": "Fin", "kind": "fin", "next": [], "tools": []}]}
        out = svc.create_process(db, dict(data))
        assert out["tracking"]["fuente"] == "x · y"
        assert [s["skills"] for s in out["steps"] if s["key"] == "a"][0][0]["slug"] == "sk-uno"
        # El editor no envía skills ni tracking: se conservan
        upd = {**data, "tracking": None, "steps": [{**s, "skills": None} for s in data["steps"]]}
        out = svc.update_process(db, out["id"], upd)
        assert out["tracking"] is not None and [s["skills"] for s in out["steps"] if s["key"] == "a"][0]
        svc.delete_process(db, out["id"])
    finally:
        db.rollback()
        db.close()
