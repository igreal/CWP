"""CWP 3.0 Spider · recorrido completo de la API de Descubrimiento y Transformación."""
from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

import app.models  # noqa: F401
from app.core.database import SessionLocal
from app.core.permissions_catalog import ensure_permissions_catalog
from app.core.security import get_password_hash
from app.core.system_role_permissions import SYSTEM_ROLE_SUPER_ADMIN, ensure_system_roles_permissions
from app.main import app
from app.models.role import Role
from app.models.user import User
from tests.test_e2e_endpoints import Tracker, assert_status

ADMIN_EMAIL = f"spider-admin-{uuid.uuid4().hex[:6]}@example.com"
ADMIN_PASSWORD = "SpiderE2e2026!x"


def _uid() -> str:
    return uuid.uuid4().hex[:10]


@pytest.fixture(scope="module")
def api():
    from app.core.tenancy import require_tenant_id
    from app.models.tenant import TenantMembership

    db = SessionLocal()
    try:
        ensure_permissions_catalog(db)
        ensure_system_roles_permissions(db)
        role = db.query(Role).filter(Role.name == SYSTEM_ROLE_SUPER_ADMIN).first()
        user = User(email=ADMIN_EMAIL, hashed_password=get_password_hash(ADMIN_PASSWORD), first_name="Spider",
                    last_name="E2E", is_superadmin=True, is_active=True, is_verified=True)
        db.add(user)
        db.flush()
        db.add(TenantMembership(tenant_id=require_tenant_id(), user_id=user.id, role_id=role.id if role else None))
        db.commit()
    finally:
        db.close()

    async def _no_limit(*a, **k):
        return None

    import app.utils.rate_limit_helpers as rl

    original = rl.apply_rate_limit
    rl.apply_rate_limit = _no_limit
    yield Tracker(TestClient(app))
    rl.apply_rate_limit = original


def test_spider_api_recorrido(api: Tracker, monkeypatch):
    """CWP 3.0 Spider: recorrido completo de Descubrimiento y Transformación por la API."""
    import json as _json
    import time as _time
    from types import SimpleNamespace

    api.login(ADMIN_EMAIL, ADMIN_PASSWORD)
    D, T = "/api/descubrimiento", "/api/transformacion"
    assert_status(api.get(f"{D}/meta"), 200, "GET meta")
    assert_status(api.get(f"{D}/resumen"), 200, "GET resumen")

    # Campaña manual: puerta legal, fuentes, reglas
    r = api.post(f"{D}/campanas", json={"name": f"E2E Spider {_uid()}", "scope": {"retencion_dias": 30}})
    assert_status(r, 201, "POST campanas")
    cid = r.json()["id"]
    assert_status(api.get(f"{D}/campanas"), 200, "GET campanas")
    assert_status(api.patch(f"{D}/campanas/{cid}", json={"description": "prueba"}), 200, "PATCH campana")
    r = api.post(f"{D}/campanas/{cid}/fuentes", json={"kind": "fs", "name": "Carpeta", "config": {"ruta": "no-existe"}})
    assert_status(r, 201, "POST fuentes")
    sid = r.json()["id"]
    assert_status(api.patch(f"{D}/fuentes/{sid}", json={"status": "pausada", "reset_cursor": True}), 200, "PATCH fuente")
    r = api.post(f"{D}/fuentes/{sid}/probar")
    assert_status(r, 200, "POST probar")
    assert r.json()["ok"] is False
    r = api.post(f"{D}/campanas/{cid}/arrancar", json={})
    assert_status(r, 400, "arrancar sin base legal")
    assert "EIPD" in r.text
    assert_status(api.get(f"{D}/campanas/{cid}/reglas"), 200, "GET reglas")
    assert_status(api.put(f"{D}/campanas/{cid}/reglas", json={"yaml": "- nada"}), 400, "PUT reglas inválidas")
    ok_rules = "- {nombre: correo, si: {tipo: email}, clase: coordinacion, confianza: 0.8}"
    assert_status(api.put(f"{D}/campanas/{cid}/reglas", json={"yaml": ok_rules}), 200, "PUT reglas")
    assert_status(api.post(f"{D}/campanas/{cid}/pausar"), 400, "pausar en borrador")
    assert_status(api.delete(f"{D}/fuentes/{sid}"), 204, "DELETE fuente")
    assert_status(api.post(f"{D}/campanas/{cid}/cerrar"), 200, "cerrar")
    assert_status(api.delete(f"{D}/campanas/{cid}"), 204, "DELETE campana")

    # Integraciones (credenciales cifradas; nunca se devuelven)
    r = api.put(f"{D}/integraciones/jira", json={"data": {"base_url": "https://jira.example.com", "pat": "secreto-123456"}})
    assert_status(r, 200, "PUT integracion")
    r = api.get(f"{D}/integraciones")
    assert_status(r, 200, "GET integraciones")
    assert "secreto-123456" not in r.text
    assert_status(api.delete(f"{D}/integraciones/jira"), 204, "DELETE integracion")

    # Unidad de Transformación y campaña de demostración completa
    assert_status(api.post(f"{D}/unidad"), 200, "POST unidad")
    assert_status(api.get(f"{D}/unidad"), 200, "GET unidad")
    r = api.post(f"{D}/demo", json={"casos": 80, "dias": 90, "mejora_desde_dias": 20, "etiquetas": 40, "con_propuestas": False})
    assert_status(r, 201, "POST demo")
    demo = r.json()
    cid = demo["campana_id"]
    r = api.get(f"{D}/campanas/{cid}")
    assert_status(r, 200, "GET campana")
    camp = r.json()
    proc = next(p for p in camp["procesos"] if p["codigo"] == "FAC-PROV")
    group = next(p for p in camp["procesos"] if not p["documentado"])
    r = api.get(f"{D}/campanas/{cid}/etiquetado")
    assert_status(r, 200, "GET etiquetado")
    art = r.json()["cola"][0]
    assert_status(api.post(f"{D}/campanas/{cid}/etiquetas", json={"artefacto": art["id"], "clase": art["clase_auto"] or "coordinacion"}),
                  200, "POST etiquetas")
    assert_status(api.post(f"{D}/campanas/{cid}/reentrenar"), 200, "POST reentrenar")
    assert_status(api.get(f"{D}/campanas/{cid}/calidad"), 200, "GET calidad")
    r = api.get(f"{D}/campanas/{cid}/artefactos?clase=entregable&limit=5")
    assert_status(r, 200, "GET artefactos")
    aid = r.json()["artefactos"][0]["id"]
    r = api.get(f"{D}/artefactos/{aid}/muestra")
    assert_status(r, 200, "GET muestra (metadatos)")
    assert r.json()["muestra"] is None
    r = api.get(f"{D}/campanas/{cid}/procesos/{proc['clave']}")
    assert_status(r, 200, "GET proceso")
    assert r.json()["oficial"]["codigo"] == "FAC-PROV"
    r = api.get(f"{D}/campanas/{cid}/procesos/{proc['clave']}/casos?limit=5")
    assert_status(r, 200, "GET casos de proceso")
    case_id = r.json()[0]["id"]
    r = api.get(f"{D}/casos/{case_id}")
    assert_status(r, 200, "GET caso")
    timeline = r.json()
    assert timeline["eventos"] and "@" not in _json.dumps([e["actor"] for e in timeline["eventos"]])
    actor_seudo = next(e["actor"] for e in timeline["eventos"] if e["actor"])
    from app.core.database import SessionLocal as _SL
    from app.models.discovery import DiscoveryActor as _DA

    _s = _SL()
    try:
        actor_id = _s.query(_DA).filter(_DA.pseudonym == actor_seudo["seudonimo"]).first().id
    finally:
        _s.close()
    assert_status(api.post(f"{D}/actores/{actor_id}/reidentificar?motivo=Prueba%20de%20auditoria%20e2e"), 200, "reidentificar")
    r = api.get(f"{D}/campanas/{cid}/actividades?proceso={proc['clave']}")
    assert_status(r, 200, "GET actividades")
    act = r.json()[0]
    assert_status(api.patch(f"{D}/actividades/{act['id']}", json={"nombre": act["nombre"]}), 200, "PATCH actividad")
    r = api.get(f"{D}/campanas/{cid}/hallazgos")
    assert_status(r, 200, "GET hallazgos")
    fid = r.json()[-1]["id"]
    assert_status(api.patch(f"{D}/hallazgos/{fid}", json={"estado": "descartado"}), 200, "PATCH hallazgo")
    assert_status(api.patch(f"{D}/hallazgos/{fid}", json={"estado": "abierto"}), 200, "PATCH hallazgo reabrir")
    r = api.post(f"{D}/campanas/{cid}/procesos-descubiertos", json={"grupo": group["clave"]})
    assert_status(r, 201, "POST proceso descubierto")
    assert_status(api.post(f"{D}/campanas/{cid}/documentar", json={"clave": proc["clave"]}), 200, "POST documentar")
    r = api.get(f"{D}/campanas/{cid}/xes")
    assert_status(r, 200, "GET xes")
    assert r.text.startswith("<?xml")
    r = api.post(f"{D}/campanas/{cid}/ejecutar", json={"sincronizar": False, "usar_llm": False})
    assert_status(r, 202, "POST ejecutar")
    from app.services.discovery.pipeline import is_running

    for _ in range(120):
        if not is_running(cid):
            break
        _time.sleep(0.5)

    # Transformación
    r = api.get(f"{T}/oportunidades?campana={cid}")
    assert_status(r, 200, "GET oportunidades")
    opps = r.json()
    triage = next(o for o in opps if o["patron"] == "triage_entrada")
    redesign = next(o for o in opps if o["intervencion"] in ("redisenar", "abandonar") and o["estado"] == "detectada")
    assert_status(api.get(f"{T}/oportunidades/{triage['id']}/borrador"), 200, "GET borrador")
    assert_status(api.get(f"{T}/catalogo?q=triage%20facturas"), 200, "GET catalogo")
    r = api.post(f"{T}/propuestas", json={"oportunidad": triage["id"]})
    assert_status(r, 201, "POST propuestas")
    pid = r.json()["id"]
    assert_status(api.get(f"{T}/propuestas"), 200, "GET propuestas")
    r = api.get(f"{T}/propuestas/{pid}")
    assert_status(r, 200, "GET propuesta")
    payload = r.json()["payload"]
    payload["riesgos"] = payload.get("riesgos", []) + ["Prueba e2e"]
    assert_status(api.put(f"{T}/propuestas/{pid}", json={"payload": payload}), 200, "PUT propuesta")
    assert_status(api.get(f"{T}/propuestas/{pid}/diff"), 200, "GET diff")

    # Aprobar exige que las tools del borrador existan y estén clasificadas:
    # en una BD sin conectores sincronizados se siembran las del payload.
    from app.models.mcp_server import McpServer
    from app.models.mcp_tool import McpTool

    slugs = list((payload.get("agente") or {}).get("mcp_tools") or [])
    slugs += list((payload.get("ampliacion") or {}).get("mcp_tools_añadir") or [])
    if slugs:
        _s = _SL()
        try:
            server = _s.query(McpServer).filter(McpServer.slug == "e2e-spider").first()
            if server is None:
                server = McpServer(slug="e2e-spider", name="E2E Spider", status="activo")
                _s.add(server)
                _s.flush()
            for slug in slugs:
                if _s.query(McpTool).filter(McpTool.slug == slug).first() is None:
                    _s.add(McpTool(server_id=server.id, slug=slug, name=slug, governance="read"))
            _s.commit()
        finally:
            _s.close()

    r = api.post(f"{T}/propuestas/{pid}/aprobar", json={"nota": "e2e"})
    assert_status(r, 200, "POST aprobar")
    assert_status(api.post(f"{T}/propuestas/{pid}/avanzar", json={}), 200, "avanzar a replay")

    def fake(messages, **kw):
        text = messages[-1]["content"]
        dec = "devolver" if "Correo a externo" in text else "escalar" if "Aprobación por correo" in text else "tramitar"
        msg = SimpleNamespace(message=SimpleNamespace(content=_json.dumps({"decision": dec, "motivo": "e2e"})))
        return SimpleNamespace(choices=[msg], usage=None)

    monkeypatch.setattr("app.services.llm.foundry_client.chat_completion", fake)
    r = api.post(f"{T}/propuestas/{pid}/replay", json={"casos": 10, "segundo_plano": False})
    assert_status(r, 202, "POST replay")
    assert r.json()["veredicto"] == "apto"
    assert_status(api.post(f"{T}/propuestas/{pid}/avanzar", json={}), 200, "avanzar a sombra")
    assert_status(api.post(f"{T}/propuestas/{pid}/sombra"), 200, "POST sombra")
    assert_status(api.post(f"{T}/propuestas/{pid}/avanzar", json={}), 400, "hitl sin revisiones")
    assert_status(api.post(f"{T}/propuestas/{pid}/avanzar", json={"forzar": True, "nota": "piloto e2e"}), 200, "hitl forzado")
    r = api.post(f"{T}/propuestas/{pid}/medir")
    assert_status(r, 200, "POST medir")
    assert r.json()["disponible"] is True
    assert_status(api.get(f"{T}/impacto"), 200, "GET impacto")
    r = api.post(f"{T}/propuestas", json={"oportunidad": redesign["id"]})
    assert_status(r, 201, "POST propuesta rediseño")
    pid2 = r.json()["id"]
    assert_status(api.post(f"{T}/propuestas/{pid2}/descartar", json={"motivo": "e2e descarte"}), 200, "POST descartar")
    other = next(o for o in opps if o["id"] not in (triage["id"], redesign["id"]))
    assert_status(api.patch(f"{T}/oportunidades/{other['id']}", json={"estado": "descartada"}), 400, "descartar sin motivo")
    assert_status(api.patch(f"{T}/oportunidades/{other['id']}", json={"estado": "descartada", "motivo": "e2e"}), 200,
                  "PATCH oportunidad")
    # Limpieza: agentes borrador y campaña de la prueba
    from app.models.agent import Agent as _Agent
    from app.models.discovery import TransformationProposal as _TP
    from app.services.agent_catalog_service import delete_agent as _del

    _s = _SL()
    try:
        for p in _s.query(_TP).filter(_TP.campaign_id == cid).all():
            ag = _s.get(_Agent, p.draft_agent_id) if p.draft_agent_id else None
            _s.delete(p)
            _s.commit()
            if ag is not None:
                _del(_s, ag)
    finally:
        _s.close()
    assert_status(api.delete(f"{D}/campanas/{cid}"), 204, "DELETE campana demo")
    api.logout()


