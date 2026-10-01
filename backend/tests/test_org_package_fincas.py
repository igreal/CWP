"""Paquete de Administración de Fincas: plan, gobierno de tools, concesiones tool a tool y sustitución."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.core.mcp_access import access_allows_tool
from app.models.agent import Agent, AgentMcpToolGrant
from app.models.knowledge_area import KnowledgeArea, RoleKnowledgeGrant
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool
from app.models.org import OrgProcess, OrgUnit
from app.models.role import Role
from app.models.role_mcp_grant import RoleMcpToolGrant
from app.services import org_package_loader as L
from app.services.agent_tool_access import resolve_agent_tool_access

KIT = Path(__file__).resolve().parents[2] / "paquetes" / "fincas"
needs_kit = pytest.mark.skipif(not (KIT / "cwp_load.py").exists(), reason="kit de fincas no disponible")


def _load():
    spec = importlib.util.spec_from_file_location("cwp_load_fincas", KIT / "cwp_load.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cfg = mod.cargar_config(str(KIT / "config.yaml"))
    paq = mod.Paquete(KIT / "paquete", cfg)
    bundle = paq.bundle()
    assert mod.validar_bundle(bundle) == []
    return paq, bundle, cfg


@needs_kit
def test_plan_fincas():
    paq, bundle, cfg = _load()
    plan = L.build_plan(paq, bundle, cfg)
    c = plan.counts()
    assert (c["agentes"], c["skills"], c["conectores MCP"], c["puestos"]) == (10, 30, 4, 7)
    assert c["unidades"] == 7 and c["procesos"] == 10 and c["tareas programadas"] == 10
    assert c["tools clasificadas"] == c["tools MCP"] == 33
    assert plan.purge_knowledge and plan.grant_operador
    assert plan.default_owner_email == "admin@cognitionworkers.com"
    mcps = {m["id"]: m for m in plan.mcps}
    assert mcps["MCP-GMAIL"]["host"] == "mcp-gmail" and mcps["MCP-GMAIL"]["port"] == 8110
    assert mcps["MCP-GMAIL"]["status"] == "activo" and mcps["MCP-GMAIL"]["simulated"] is False
    gov = {t["slug"]: t["governance"] for t in mcps["MCP-GMAIL"]["tools"]}
    assert gov["gmail_leer"] == "read" and gov["gmail_crear_borrador"] == "external"
    for a in plan.agents:
        assert a["enabled"] is True
        assert all(g["level"] == "custom" and g["tools"] for g in a["mcps"]), a["id"]
        assert "Líneas rojas" in a["mission"] and "Protección de datos" in a["mission"]
    # gmail_enviar no se concede a ningún agente
    assert not any("gmail_enviar" in g["tools"] for a in plan.agents for g in a["mcps"])
    # HUM-07 externo, dependencia punteada
    hum07 = next(p for p in plan.positions if p["code"] == "HUM-07")
    assert hum07["external"] is True
    assert not plan.warnings or all("HUM-07" in w for w in plan.warnings)


@needs_kit
def test_apply_fincas_borra_todo_y_concede(tmp_path):
    Base.metadata.create_all(bind=engine)
    paq, bundle, cfg = _load()
    plan = L.build_plan(paq, bundle, cfg)
    db: Session = SessionLocal()
    try:
        role = db.query(Role).filter(Role.name == "operador").first()
        if role is None:
            role = Role(name="operador", is_system=True)
            db.add(role)
            db.flush()
        viejo = KnowledgeArea(slug="otra-org-conocimiento", name="Vieja", path_prefix="otra-org-conocimiento/")
        general = db.query(KnowledgeArea).filter(KnowledgeArea.slug == "general").first()
        if general is None:
            general = KnowledgeArea(slug="general", name="General", path_prefix="general/")
            db.add(general)
        db.add(viejo)
        db.flush()

        L.wipe(db, plan)
        L.insert(db, plan)
        assert L.verify(db, plan) == []
        slugs = {a.slug for a in db.query(KnowledgeArea).all()}
        assert "otra-org-conocimiento/" in plan.purged_prefixes
        assert "otra-org-conocimiento" not in slugs and "general" in slugs
        assert db.query(Agent).count() == 10
        assert db.query(OrgUnit).count() == 7 and db.query(OrgProcess).count() == 10
        assert db.query(McpTool).filter(McpTool.governance == "").count() == 0

        # Acceso efectivo: DW-05 puede preparar lotes y leer saldos, no ve Gmail para enviar
        dw05 = db.query(Agent).filter(Agent.slug == "dw-05-contabilidad").one()
        acc = resolve_agent_tool_access(dw05)
        cp = db.query(McpServer).filter(McpServer.slug == "mcp-contaplus").one()
        tools = {t.name: t for t in cp.tools}
        assert acc.is_tool_allowed(tools["contaplus_preparar_enlace"], cp)
        assert acc.is_tool_allowed(tools["contaplus_saldos"], cp)
        gm = db.query(McpServer).filter(McpServer.slug == "mcp-gmail").one()
        gtools = {t.name: t for t in gm.tools}
        assert not acc.is_tool_allowed(gtools["gmail_enviar"], gm)
        assert not acc.is_tool_allowed(gtools["gmail_crear_borrador"], gm)
        assert db.query(AgentMcpToolGrant).count() == plan.counts()["concesiones tool a tool"]

        # Rol operador: tools usadas por los agentes y lectura del conocimiento del paquete
        granted = {g.mcp_tool_id for g in db.query(RoleMcpToolGrant).filter(RoleMcpToolGrant.role_id == role.id)}
        assert gtools["gmail_crear_borrador"].id in granted and gtools["gmail_enviar"].id not in granted
        assert access_allows_tool("custom", gtools["gmail_leer"].id, granted, governance="read")
        n_areas = db.query(RoleKnowledgeGrant).filter(RoleKnowledgeGrant.role_id == role.id).count()
        assert n_areas >= len(plan.knowledge_areas)

        # Idempotente
        L.wipe(db, plan)
        L.insert(db, plan)
        assert L.verify(db, plan) == []
    finally:
        db.rollback()
        db.close()
