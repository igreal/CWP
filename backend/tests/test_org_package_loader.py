"""Carga de paquetes de organización (kit Subacuático.com) en las tablas de CWP."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.models.agent import Agent
from app.models.mcp_server import McpServer
from app.models.org import OrgPerson, OrgPersonAgent, OrgProcess, OrgUnit
from app.models.skill import Skill
from app.services import org_package_loader as L

KIT = Path(__file__).resolve().parents[2] / "paquetes" / "subacuatico"
needs_kit = pytest.mark.skipif(not (KIT / "cwp_load.py").exists(), reason="kit de Subacuático no disponible")


def _load_kit(humanos: dict | None = None):
    spec = importlib.util.spec_from_file_location("cwp_load_test", KIT / "cwp_load.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cfg = mod.cargar_config(str(KIT / "config.example.yaml"))
    cfg["humanos"] = humanos or {"HUM-01": "Ana Directora <ana@example.com>", "HUM-03": "editor@example.com"}
    paq = mod.Paquete(KIT / "paquete", cfg)
    bundle = paq.bundle()
    assert mod.validar_bundle(bundle) == []
    return paq, bundle, cfg


# ─── parsers puros ───


def test_parse_person_formats():
    assert L.parse_person("Ana <ANA@x.es>") == {"name": "Ana", "email": "ana@x.es"}
    assert L.parse_person("luis.perez@x.es") == {"name": "Luis Perez", "email": "luis.perez@x.es"}
    assert L.parse_person("Marta") == {"name": "Marta", "email": None}
    assert L.parse_person(None) is None


def test_parse_organigrama_units_and_reports():
    md = """```mermaid
flowchart TB
  HUM01["Dir"]
  subgraph ED["Editorial"]
    HUM03["Editora"]
    DW01["Estratega"]
  end
  HUM01 --> HUM03
  HUM01 -.convenio.-> HUM06
  HUM03 --> DW01
```"""
    o = L.parse_organigrama(md)
    assert o["units"][0]["name"] == "Editorial"
    assert o["member_unit"] == {"HUM-03": "ED", "DW-01": "ED"}
    assert o["reports"]["HUM-03"] == "HUM-01"
    assert o["reports"]["DW-01"] == "HUM-03"
    assert "HUM-06" in o["external"]


def test_parse_sop_table_and_list():
    fm = {"id": "SOP-X", "nombre": "Prueba", "propietario": "DW-00", "aprobador": "HUM-03"}
    table = """| # | Paso | Quién | Salida | Plazo |
|---|---|---|---|---|
| 1 | Brief | DW-01 | `brief` | D-10 |
| 2 | Verificación | DW-04 (+ HUM-06 si procede) | ok | D-4 |
| 3 | Aprobación editorial | HUM-03 | aprobado | D-2 |

**Reglas**: un veto vuelve al paso 1."""
    (p,) = L.parse_sop(fm, table)
    assert [s["lane"] for s in p["steps"]] == ["DW-01", "DW-04", "HUM-03"]
    assert p["steps"][0]["sla"] == "D-10"
    assert p["steps"][1]["ids"] == ["DW-04", "HUM-06"]
    assert any("veto" in n for n in p["notes"])
    lista = "1. **Buscar** activos (DW-15).\n2. **Aprobación** final.\n3. Catalogar."
    (q,) = L.parse_sop(fm, lista)
    assert [s["lane"] for s in q["steps"]] == ["DW-15", "HUM-03", "DW-00"]
    secciones = "## A. Uno\n\n1. Paso a (DW-01)\n\n## B. Dos\n\n1. Paso b (DW-02)\n"
    procs = L.parse_sop(fm, secciones)
    assert [x["code"] for x in procs] == ["SOP-X-A", "SOP-X-B"]


# ─── paquete completo ───


@needs_kit
def test_build_plan_subacuatico():
    paq, bundle, cfg = _load_kit()
    plan = L.build_plan(paq, bundle, cfg)
    c = plan.counts()
    assert c["agentes"] == 18 and c["skills"] == 57 and c["conectores MCP"] == 20
    assert c["puestos"] == 6 and c["personas"] == 2
    assert c["unidades"] == 6  # raíz + 5 áreas del organigrama
    assert c["procesos"] >= 8
    assert c["tareas programadas"] == 15
    assert plan.org_name == "Subacuático.com"
    # Cada agente tiene prompt compilado con las líneas rojas y conocimiento de organización
    for a in plan.agents:
        assert "Líneas rojas" in a["mission"]
        assert any(s.endswith("-organizacion") for s in a["knowledge_areas"])
        assert all(g["level"] in ("read", "all") for g in a["mcps"])
    # Dependencias: todos los HUM salvo la dirección reportan a HUM-01
    boss = {p["code"]: p["reports_to"] for p in plan.positions}
    assert boss["HUM-01"] is None and boss["HUM-03"] == "HUM-01"
    # Los DW aparecen como responsabilidad delegada en su puesto supervisor
    hum03 = next(p for p in plan.positions if p["code"] == "HUM-03")
    delegated = [r for r in hum03["responsibilities"] if r["dara"] == "delegar"]
    assert {r["agent"] for r in delegated} == {"DW-01", "DW-02", "DW-03", "DW-08", "DW-10"}
    # Ninguna aprobación queda en carril de agente
    for pr in plan.processes:
        lanes = {l["key"]: l for l in pr["lanes"]}
        for s in pr["steps"]:
            if s["kind"] == "aprobacion":
                assert lanes[s["lane"]]["kind"] != "agente", (pr["code"], s["name"])


@needs_kit
def test_apply_replaces_org_in_one_transaction(tmp_path, monkeypatch):
    Base.metadata.create_all(bind=engine)
    paq, bundle, cfg = _load_kit()
    plan = L.build_plan(paq, bundle, cfg)
    db: Session = SessionLocal()
    try:
        L.wipe(db, plan)
        L.insert(db, plan)
        assert L.verify(db, plan) == []
        assert db.query(Agent).count() == 18
        assert db.query(Skill).filter(Skill.status == "publicado").count() == 57
        assert db.query(McpServer).filter(McpServer.slug == "mcp-cms", McpServer.status == "inactivo").count() == 1
        assert db.query(OrgUnit).count() == 6
        assert db.query(OrgProcess).count() == len(plan.processes)
        # HUM-03 asignado → responsable de sus 5 DW (CWM regla 1)
        editor = db.query(OrgPerson).filter(OrgPerson.email == "editor@example.com").one()
        assert db.query(OrgPersonAgent).filter(OrgPersonAgent.person_id == editor.id).count() == 5
        dw03 = db.query(Agent).filter(Agent.slug == "dw-03-redactor-editorial").one()
        assert dw03.enabled is False
        # La ficha del agente se puede serializar (reglas como texto)
        from app.services.agent_catalog_service import agent_to_out
        assert all(isinstance(r, str) for r in dw03.reglas)
        agent_to_out(dw03, db=db)
        assert {s.slug for s in dw03.skills} >= {"sk-redactar-articulo"}
        assert dw03.trigger_config == {"programadas": []} or "programadas" in dw03.trigger_config
        # Segunda pasada: idempotente (sustituye, no duplica)
        L.wipe(db, plan)
        L.insert(db, plan)
        assert L.verify(db, plan) == []
    finally:
        db.rollback()
        db.close()
