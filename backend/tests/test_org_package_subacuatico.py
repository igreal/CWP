"""Paquete de Subacuático (afiliación): plan, canales del bus, concesiones tool a tool y sustitución."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.models.agent import Agent, AgentMcpToolGrant
from app.models.agent_bus import BusChannel
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool
from app.models.org import OrgProcess, OrgUnit
from app.models.role import Role
from app.services import org_package_loader as L
from app.services.agent_tool_access import resolve_agent_tool_access

KIT = Path(__file__).resolve().parents[2] / "paquetes" / "subacuatico-afiliados"
needs_kit = pytest.mark.skipif(not (KIT / "cwp_load.py").exists(), reason="kit de Subacuático no disponible")


def _load():
    spec = importlib.util.spec_from_file_location("cwp_load_subacuatico", KIT / "cwp_load.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cfg = mod.cargar_config(str(KIT / "config.yaml"))
    paq = mod.Paquete(KIT / "paquete", cfg)
    bundle = paq.bundle()
    assert mod.validar_bundle(bundle) == []
    return paq, bundle, cfg


@needs_kit
def test_plan_subacuatico():
    paq, bundle, cfg = _load()
    plan = L.build_plan(paq, bundle, cfg)
    c = plan.counts()
    assert (c["agentes"], c["puestos"], c["conectores MCP"], c["canales de mensajería"]) == (12, 7, 11, 7)
    assert c["skills"] == 37 and c["procesos"] == 11 and c["tareas programadas"] == 18
    assert c["tools clasificadas"] == c["tools MCP"]
    assert plan.org_slug == "subacuatico" and plan.org_name == "Subacuático"
    canales = {ch["slug"]: ch for ch in plan.channels}
    assert canales["revision"]["subscribers"] == ["dw-05-responsable-calidad"]
    assert canales["compromisos-marca"]["requires_approval"] is True
    assert set(canales["publicado"]["subscribers"]) == {"dw-07-responsable-analitica", "dw-10-comunidad"}
    for a in plan.agents:
        assert all(g["level"] == "custom" and g["tools"] for g in a["mcps"]), a["id"]
        assert "Líneas rojas" in a["mission"] and "Seguridad del buceo" in a["mission"]
        assert "{{REGLAS_COMUNES}}" not in a["mission"]
        assert a["checkpoint"]["max_tool_rounds"] >= 15 and a["checkpoint"]["max_tokens"] >= 6000
    concedidas = {t for a in plan.agents for g in a["mcps"] for t in g["tools"]}
    assert "gmail_enviar" not in concedidas
    # Solo DW-06 publica en plataformas
    publicar = {"wp_programar", "yt_subir_video", "ig_programar", "tt_programar"}
    for a in plan.agents:
        tiene = publicar & {t for g in a["mcps"] for t in g["tools"]}
        assert not tiene or a["id"] == "DW-06", a["id"]
    mcps = {m["id"]: m for m in plan.mcps}
    assert mcps["MCP-MEDIA"]["host"] == "mcp-media" and mcps["MCP-MEDIA"]["port"] == 8126
    gov = {t["slug"]: t["governance"] for t in mcps["MCP-WORDPRESS"]["tools"]}
    assert gov["wp_programar"] == "external" and gov["wp_leer_entrada"] == "read"
    assert {t["governance"] for t in mcps["MCP-MEDIA"]["tools"]} == {"read", "write"}
    assert not plan.warnings or all("HUM-07" in w for w in plan.warnings)


@needs_kit
def test_apply_subacuatico_canales_y_sustitucion():
    Base.metadata.create_all(bind=engine)
    paq, bundle, cfg = _load()
    plan = L.build_plan(paq, bundle, cfg)
    db: Session = SessionLocal()
    try:
        if db.query(Role).filter(Role.name == "operador").first() is None:
            db.add(Role(name="operador", is_system=True))
            db.flush()
        db.add(BusChannel(slug="canal-viejo", name="Viejo", subscribers=["agente-inexistente"]))
        db.flush()
        L.wipe(db, plan)
        L.insert(db, plan)
        assert L.verify(db, plan) == []
        slugs = {c.slug for c in db.query(BusChannel).all()}
        assert "canal-viejo" not in slugs and {"revision", "publicacion", "compromisos-marca"} <= slugs
        agentes = {a.slug for a in db.query(Agent).all()}
        for ch in db.query(BusChannel).all():
            assert set(ch.subscribers) <= agentes
        assert db.query(Agent).count() == 12 and db.query(OrgProcess).count() == 11
        assert db.query(OrgUnit).count() == 7
        assert db.query(McpTool).filter(McpTool.governance == "").count() == 0
        dw06 = db.query(Agent).filter(Agent.slug == "dw-06-responsable-publicacion").one()
        dw03 = db.query(Agent).filter(Agent.slug == "dw-03-redactor").one()
        wp = db.query(McpServer).filter(McpServer.slug == "mcp-wordpress").one()
        tools = {t.name: t for t in wp.tools}
        assert resolve_agent_tool_access(dw06).is_tool_allowed(tools["wp_programar"], wp)
        assert not resolve_agent_tool_access(dw03).is_tool_allowed(tools["wp_programar"], wp)
        assert resolve_agent_tool_access(dw03).is_tool_allowed(tools["wp_crear_borrador"], wp)
        from app.services.llm.agent_limits import chat_max_tokens, chat_max_tool_rounds
        assert chat_max_tool_rounds(dw03) == 35 and chat_max_tokens(dw03) == 16000
        assert db.query(AgentMcpToolGrant).count() == plan.counts()["concesiones tool a tool"]
        # Idempotente
        L.wipe(db, plan)
        L.insert(db, plan)
        assert L.verify(db, plan) == []
    finally:
        db.rollback()
        db.close()
