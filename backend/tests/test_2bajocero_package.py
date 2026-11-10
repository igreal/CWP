"""Batería de aceptación del paquete 2bajocero.

Comprueba que los seis departamentos comparten el mismo kit sin colisiones, que
los permisos son tool-a-tool, que el conocimiento queda namespaced por vertical
y que el runtime previsto es razonable antes de activar tareas programadas.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.services.cwpkg.archive import build_package, open_package
from app.services.cwpkg.plan import build_company_plan
from app.services.knowledge_access import KnowledgeAccess, KnowledgeAreaGrant
from app.services import knowledge_tools as KT
from app.services import runtime_quota as RQ

_HERE = Path(__file__).resolve()
_PKG_CANDIDATES = [Path("/app/paquetes/2bajocero")]
if len(_HERE.parents) > 2:
    _PKG_CANDIDATES.insert(0, _HERE.parents[2] / "paquetes" / "2bajocero")
PKG_DIR = next((p for p in _PKG_CANDIDATES if p.is_dir()), _PKG_CANDIDATES[0])
DEPARTMENTS = ["pymes", "bienestar", "buceo", "empleo", "ahorro", "ia"]
BRANDS = {
    "pymes": "Pymetódica",
    "bienestar": "Pausa Útil",
    "buceo": "Subacuático",
    "empleo": "Empleo Público Claro",
    "ahorro": "Gasto Bajo Cero",
    "ia": "Cognition Workers",
}
EXPECTED_MCPS = {
    "mcp-gmail", "mcp-docs", "mcp-wordpress", "mcp-youtube", "mcp-meta",
    "mcp-tiktok", "mcp-analitica", "mcp-afiliados", "mcp-media",
    "mcp-investigacion", "mcp-contenidos",
}
PUBLISH_TOOLS = {
    "wp_programar", "yt_subir_video", "ig_programar", "tt_programar",
    "tt_publicar", "fb_publicar", "tg_publicar",
}
IDEATION_SKILLS = {
    "SK-INVESTIGAR-TEMAS", "SK-PUNTUAR-IDEA", "SK-MANTENER-BACKLOG",
    "SK-VIGILAR-TENDENCIAS",
}
REQUIRED_VERTICAL_DOCS = {
    "04-guia-estilo.md",
    "10-canales.md",
    "11-seo-y-pilares.md",
    "12-temporadas.md",
    "14-referentes.md",
}


@pytest.fixture(scope="module")
def company_plan():
    pkg = open_package(build_package(PKG_DIR))
    try:
        yield build_company_plan(pkg)
    finally:
        pkg.cleanup()


def _dept(company_plan, slug):
    return next(d for d in company_plan.departments if d.spec.slug == slug)


def _files(dept_plan):
    return {f["path"]: f.get("content", "") for f in dept_plan.plan.files}


def test_estructura_completa_de_los_6_verticales(company_plan):
    assert [d.spec.slug for d in company_plan.departments] == DEPARTMENTS
    assert {m["slug"] for m in company_plan.mcps} == EXPECTED_MCPS
    for dept in company_plan.departments:
        counts = dept.plan.counts()
        assert (counts["agentes"], counts["skills"], counts["procesos"]) == (13, 38, 11)
        assert counts["canales de mensajería"] == 7
        assert counts["tareas programadas"] == 19
        assert counts["tools clasificadas"] == counts["tools MCP"] == 123
        assert counts["concesiones tool a tool"] == 243
        assert {a["id"] for a in dept.plan.agents} == {f"DW-{i:02d}" for i in range(13)}


def test_independencia_de_agentes_skills_conocimiento_y_bus(company_plan):
    for dept in company_plan.departments:
        slug = dept.spec.slug
        plan = dept.plan
        skill_slugs = {s["slug"] for s in plan.skills}
        agent_slugs = {a["slug"] for a in plan.agents}
        knowledge_slugs = {a["slug"] for a in plan.knowledge_areas}
        files = _files(dept)

        assert files and all(path.startswith(f"d/{slug}/") for path in files)
        for other in DEPARTMENTS:
            if other != slug:
                assert not any(path.startswith(f"d/{other}/") for path in files)
                assert all(a["prefix"].startswith(f"d/{slug}/") for a in plan.knowledge_areas)

        for agent in plan.agents:
            assert set(agent["skills"]) <= skill_slugs
            assert set(agent["knowledge_areas"]) <= knowledge_slugs
            assert agent["mission"] and agent["checkpoint"]["max_tool_rounds"] >= 15
        for channel in plan.channels:
            assert set(channel["subscribers"]) <= agent_slugs
        for process in plan.processes:
            for lane in process["lanes"]:
                if lane.get("agent"):
                    assert lane["agent"] in {a["id"] for a in plan.agents}


def test_permisos_mcp_son_minimos_y_publicar_es_solo_dw06(company_plan):
    for dept in company_plan.departments:
        for agent in dept.plan.agents:
            assert agent["mcps"], agent["id"]
            for grant in agent["mcps"]:
                assert grant["level"] == "custom"
                assert grant["tools"], f'{dept.spec.slug}:{agent["id"]}:{grant["slug"]}'
            allowed = {tool for grant in agent["mcps"] for tool in grant["tools"]}
            assert not (allowed & PUBLISH_TOOLS) or agent["id"] == "DW-06"
    for mcp in company_plan.mcps:
        assert mcp["status"] == "activo" and mcp["host"] and mcp["port"]
        assert {tool["governance"] for tool in mcp["tools"]} <= {"read", "write", "external", "legacy"}
        assert all(tool["governance"] for tool in mcp["tools"])


def test_knowledge_acl_no_deja_leer_otro_departamento(monkeypatch, tmp_path):
    access = KnowledgeAccess(
        areas={
            "pymes-conocimiento": KnowledgeAreaGrant(
                slug="pymes-conocimiento", name="Pymes · Conocimiento",
                path_prefix="d/pymes/conocimiento/", description=None, level="read"),
            "agencia": KnowledgeAreaGrant(
                slug="agencia", name="Agencia", path_prefix="agencia/",
                description=None, level="read", general=True),
        }
    )
    from app.services.knowledge_storage import MemoryKnowledgeStorage
    store = MemoryKnowledgeStorage()
    store.save("d/pymes/conocimiento/marca.md", b"Pymetodica")
    store.save("d/buceo/conocimiento/marca.md", b"Subacuatico")
    store.save("agencia/README.md", b"Agencia")
    monkeypatch.setattr(KT, "get_knowledge_storage", lambda: store)

    areas = json.loads(KT.execute_knowledge_tool(KT.KNOWLEDGE_LISTAR, {}, access))
    assert {a["ruta"] for a in areas["areas"]} == {"d/pymes/conocimiento/", "agencia/"}
    assert json.loads(KT.execute_knowledge_tool(
        KT.KNOWLEDGE_LEER, {"ruta": "d/pymes/conocimiento/marca.md"}, access))["ok"] is True
    denied = json.loads(KT.execute_knowledge_tool(
        KT.KNOWLEDGE_LEER, {"ruta": "d/buceo/conocimiento/marca.md"}, access))
    assert denied["ok"] is False and "No tienes acceso" in denied["error"]


def test_cuota_global_limita_todos_los_agentes_a_la_vez(monkeypatch):
    RQ._active.clear()
    monkeypatch.setattr(RQ, "limits", lambda tenant_id: (3, 0, False))
    assert RQ.acquire("tenant") and RQ.acquire("tenant") and RQ.acquire("tenant")
    assert not RQ.acquire("tenant")
    RQ.release("tenant")
    assert RQ.acquire("tenant")
    RQ._active.clear()


def test_rendimiento_declarativo_antes_de_activar_triggers(company_plan):
    # 78 agentes activos, pero 114 disparos declarados y desactivados por defecto.
    # La cuota real se prueba aparte: la plataforma nunca lanza los 78 a la vez.
    total_agents = sum(len(d.plan.agents) for d in company_plan.departments)
    scheduled = [
        task for d in company_plan.departments for a in d.plan.agents
        for task in a["trigger_config"].get("programadas", [])
    ]
    assert total_agents == 78 and len(scheduled) == 114
    assert all(not task["activa"] for task in scheduled)
    assert all(a["enabled"] for d in company_plan.departments for a in d.plan.agents)


def test_contenido_minimo_por_vertical(company_plan):
    for dept in company_plan.departments:
        files = _files(dept)
        slug = dept.spec.slug
        for name in REQUIRED_VERTICAL_DOCS:
            path = f"d/{slug}/conocimiento/{name}"
            assert path in files, f"{slug}: falta {name}"
        marca = files[f"d/{slug}/organizacion/marca.md"]
        assert f"- Nombre: {BRANDS[slug]}" in marca
        ideation = {s["id"]: s for s in dept.plan.skills if s["id"] in IDEATION_SKILLS}
        assert set(ideation) == IDEATION_SKILLS
        assert all(BRANDS[slug] in (s["summary"] or "") for s in ideation.values())


def test_kit_base_no_filtra_dominio_de_subacuatico(company_plan):
    forbidden = re.compile(r"subacu[aá]tico|buceo|scuba|submarinismo|escafandra|open water", re.I)
    offenders = []
    for dept in company_plan.departments:
        if dept.spec.slug == "buceo":
            continue
        for agent in dept.plan.agents:
            if forbidden.search(agent["mission"] or ""):
                offenders.append(f'{dept.spec.slug}:{agent["id"]}')
        for path, content in _files(dept).items():
            if "/conocimiento_departamentos/" in path:
                continue
            if forbidden.search(content):
                offenders.append(path)
    assert not offenders
