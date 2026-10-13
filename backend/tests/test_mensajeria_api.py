"""CWP 3.2 · recorrido de la API de Mi inbox (panel y bandeja) y de Supervisión → Mensajería."""
from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import app.models  # noqa: F401
from app.core.database import SessionLocal
from app.core.permissions_catalog import ensure_permissions_catalog
from app.core.security import get_password_hash
from app.core.system_role_permissions import SYSTEM_ROLE_SUPER_ADMIN, ensure_system_roles_permissions
from app.main import app
from app.models.agent import Agent
from app.models.role import Role
from app.models.user import User
from app.services import agent_bus as BUS
from tests.test_e2e_endpoints import Tracker, assert_status

ADMIN_EMAIL = f"bus-admin-{uuid.uuid4().hex[:6]}@example.com"
ADMIN_PASSWORD = "BusE2e2026!x"
TAG = uuid.uuid4().hex[:5]


@pytest.fixture(scope="module")
def api():
    from app.core.tenancy import require_tenant_id
    from app.models.tenant import TenantMembership

    db = SessionLocal()
    try:
        ensure_permissions_catalog(db)
        ensure_system_roles_permissions(db)
        role = db.query(Role).filter(Role.name == SYSTEM_ROLE_SUPER_ADMIN).first()
        user = User(email=ADMIN_EMAIL, hashed_password=get_password_hash(ADMIN_PASSWORD), first_name="Bus",
                    last_name="E2E", is_superadmin=True, is_active=True, is_verified=True)
        db.add(user)
        db.flush()
        db.add(TenantMembership(tenant_id=require_tenant_id(), user_id=user.id, role_id=role.id if role else None))
        a = Agent(slug=f"api-a-{TAG}", name=f"DW-X{TAG} Emisor", enabled=True, owner_user_id=user.id)
        b = Agent(slug=f"api-b-{TAG}", name=f"DW-Y{TAG} Receptor", enabled=True, owner_user_id=user.id)
        db.add_all([a, b])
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


def test_recorrido_mensajeria_y_bandeja(api: Tracker, monkeypatch):
    monkeypatch.setattr(BUS, "_submit", lambda tid, mid: BUS._execute(tid, mid) or True)
    monkeypatch.setattr(BUS, "signal", lambda tid, mid: False)

    def fake_send(db_, session, user, text, files=None):
        return None, SimpleNamespace(content_html="<p>Recibido y hecho</p>"), None

    monkeypatch.setattr("app.services.inbox_service.send_message", fake_send)
    a, b = f"api-a-{TAG}", f"api-b-{TAG}"
    M = "/api/mensajeria"
    api.login(ADMIN_EMAIL, ADMIN_PASSWORD)

    assert_status(api.get(f"{M}/resumen"), 200, "GET resumen")
    r = api.get(f"{M}/agentes")
    assert_status(r, 200, "GET agentes")
    assert any(x["slug"] == b for x in r.json()["agentes"])

    # Canal con aprobación
    r = api.post(f"{M}/canales", json={"nombre": f"Avisos {TAG}", "suscriptores": [b], "requiere_aprobacion": True})
    assert_status(r, 200, "POST canal")
    slug = r.json()["slug"]
    assert r.json()["suscriptores"] == [b]
    assert_status(api.post(f"{M}/canales", json={"nombre": f"Avisos {TAG}"}), 400, "canal duplicado")
    assert_status(api.get(f"{M}/canales"), 200, "GET canales")

    # Una persona publica en el canal: espera aprobación; se edita, se aprueba y se entrega
    r = api.post(f"{M}/mensajes", json={"canal": slug, "mensaje": "Revisa los cobros de hoy", "tipo": "instruccion"})
    assert_status(r, 200, "POST mensaje canal")
    m = r.json()
    assert m["estado"] == "pendiente_aprobacion" and m["codigo"].startswith("MSG-")
    r = api.patch(f"{M}/mensajes/{m['codigo']}", json={"mensaje": "Revisa los cobros de hoy y de ayer"})
    assert_status(r, 200, "PATCH editar")
    assert r.json()["cuerpo"].endswith("y de ayer")
    r = api.post(f"{M}/mensajes/{m['codigo']}/aprobar", json={"nota": "ok"})
    assert_status(r, 200, "aprobar")
    assert r.json()["estado"] == "entregado"
    assert_status(api.post(f"{M}/mensajes/{m['codigo']}/cancelar", json={}), 400, "cancelar entregado")

    # Mensaje directo retenido y cancelado
    r = api.post(f"{M}/mensajes", json={"destino": b, "mensaje": "Prepara la remesa"})
    assert_status(r, 200, "POST directo")
    assert r.json()["estado"] == "entregado"
    BUS_PAUSE = api.patch(f"{M}/canales/{slug}", json={"pausado": True, "requiere_aprobacion": False})
    assert_status(BUS_PAUSE, 200, "pausar canal")
    r = api.post(f"{M}/mensajes", json={"canal": slug, "mensaje": "Esto espera"})
    code = r.json()["codigo"]
    assert r.json()["estado"] == "en_cola"
    assert_status(api.post(f"{M}/mensajes/{code}/retener", json={"nota": "no"}), 200, "retener")
    assert_status(api.post(f"{M}/mensajes/{code}/cancelar", json={"nota": "fuera"}), 200, "cancelar")
    assert_status(api.post(f"{M}/mensajes/{code}/liberar", json={}), 400, "liberar cancelado")
    assert_status(api.delete(f"{M}/canales/{slug}"), 200, "borrar canal")

    r = api.get(f"{M}/mensajes", params={"agente": b})
    assert_status(r, 200, "GET mensajes por agente")
    assert len(r.json()["mensajes"]) >= 3
    hilo = r.json()["mensajes"][0]["hilo"]
    assert_status(api.get(f"{M}/hilos/{hilo}"), 200, "GET hilo")
    assert_status(api.get(f"{M}/mensajes/{code}"), 200, "GET mensaje")
    assert_status(api.get(f"{M}/mensajes/MSG-999999"), 404, "mensaje inexistente")

    # Bandeja: el agente avisó al usuario (respuesta a sus mensajes) y el panel lo lista
    B = "/api/bandeja"
    r = api.get(B)
    assert_status(r, 200, "GET bandeja")
    avisos = r.json()["avisos"]
    assert any(x["tipo"] == "respuesta" for x in avisos)
    nid = avisos[0]["id"]
    assert_status(api.patch(f"{B}/{nid}", json={"leido": True}), 200, "marcar leído")
    assert_status(api.patch(f"{B}/{nid}", json={"archivado": True}), 200, "archivar")
    r = api.get(B, params={"filtro": "archivados"})
    assert any(x["id"] == nid for x in r.json()["avisos"])
    assert_status(api.post(f"{B}/leer-todo"), 200, "leer todo")
    assert_status(api.get(f"{B}/contadores"), 200, "contadores")
    r = api.post(f"{B}/{nid}/responder", json={"texto": "Gracias"})
    assert_status(r, 200, "responder")
    assert r.json()["mensaje"]["para"] == b

    r = api.get(f"{B}/panel")
    assert_status(r, 200, "GET panel")
    p = r.json()
    assert any(x["slug"] == a for x in p["agentes"]) and "trabajando" in p["totales"]

    # Limpieza
    db = SessionLocal()
    try:
        from app.models.agent_bus import AgentNotice, BusMessage
        from app.services.agent_catalog_service import delete_agent

        for x in db.query(BusMessage).all():
            if x.recipient == b or any(d.get("agente") == b for d in x.deliveries or []):
                db.delete(x)
        ids = [ag.id for ag in db.query(Agent).filter(Agent.slug.in_([a, b])).all()]
        db.query(AgentNotice).filter(AgentNotice.agent_id.in_(ids)).delete(synchronize_session=False)
        db.commit()
        for ag in db.query(Agent).filter(Agent.slug.in_([a, b])).all():
            delete_agent(db, ag)
    finally:
        db.close()
