"""CWP 5.0 · departamentos: aislamiento (ORM y RLS), conocimiento general, contexto del superadmin,
mensajería entre departamentos, cuotas del runtime 24/7 y tipos de tarea."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta

import pytest
from sqlalchemy import text

from app.core.database import SessionLocal
from app.core.tenancy import (
    TenantContextError,
    current_tenant_id,
    current_department_id,
    department_scope,
    mark_general,
    system_scope,
    tenant_scope,
)
from app.models.agent import Agent
from app.models.knowledge_area import KnowledgeArea

SUPER_EMAIL = "superadmin-5@example.com"
SUPER_PWD = "Sup3r-Admin-5.0!x"


def _u() -> str:
    return uuid.uuid4().hex[:8]


@pytest.fixture()
def db():
    s = SessionLocal()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


@pytest.fixture()
def dos_deptos(db):
    """Dos departamentos de la empresa por defecto, con un agente y un área propia cada uno."""
    from app.models.department import Department
    from app.services.department_service import create_department

    tid = current_tenant_id()
    tag = _u()
    a = create_department(db, slug=f"a-{tag}", name="Depto A", color="#AA0000", label="A")
    b = create_department(db, slug=f"b-{tag}", name="Depto B", color="#0000AA", label="B")
    db.commit()
    ids = {"a": str(a.id), "b": str(b.id), "tag": tag, "tid": tid}
    for key in ("a", "b"):
        with department_scope(ids[key]):
            db.add(Agent(slug=f"dw-{tag}", name=f"Agente {key}", type="own", mode="reactive", status="prototipo",
                         enabled=True, mission="m", reglas=[], response_config={}, routing_users=[], alcance=[]))
            db.add(KnowledgeArea(slug=f"kb-{key}-{tag}", name=f"KB {key}", path_prefix=f"d/{key}-{tag}/kb/"))
            db.flush()
    db.add(mark_general(KnowledgeArea(slug=f"kb-gen-{tag}", name="General", path_prefix=f"gen-{tag}/")))
    db.commit()
    yield ids
    db.rollback()
    for key in ("a", "b"):
        d = db.get(Department, ids[key])
        if d is not None:
            db.delete(d)  # CASCADE: agentes y áreas del departamento
    db.query(KnowledgeArea).filter(KnowledgeArea.slug == f"kb-gen-{tag}").delete()
    db.commit()


# ─────────────────────────── aislamiento ───────────────────────────


def test_orm_aisla_departamentos_y_comparte_lo_general(db, dos_deptos):
    tag = dos_deptos["tag"]
    with department_scope(dos_deptos["a"]):
        agents = db.query(Agent).filter(Agent.slug == f"dw-{tag}").all()
        assert [a.name for a in agents] == ["Agente a"]
        slugs = {k.slug for k in db.query(KnowledgeArea).filter(KnowledgeArea.slug.like(f"%{tag}")).all()}
        assert slugs == {f"kb-a-{tag}", f"kb-gen-{tag}"}
    with department_scope(dos_deptos["b"]):
        slugs = {k.slug for k in db.query(KnowledgeArea).filter(KnowledgeArea.slug.like(f"%{tag}")).all()}
        assert slugs == {f"kb-b-{tag}", f"kb-gen-{tag}"}
    # vista de empresa (procesos internos): ve los dos
    with department_scope(None):
        assert db.query(Agent).filter(Agent.slug == f"dw-{tag}").count() == 2
    db.rollback()


def test_rls_aisla_departamentos_en_sql(db, dos_deptos):
    if db.bind.dialect.name != "postgresql":
        pytest.skip("RLS solo en PostgreSQL")
    tag = dos_deptos["tag"]
    with department_scope(dos_deptos["a"]):
        db.rollback()
        n = db.execute(text("SELECT count(*) FROM agents WHERE slug = :s"), {"s": f"dw-{tag}"}).scalar()
        kb = db.execute(text("SELECT count(*) FROM knowledge_areas WHERE slug LIKE :s"), {"s": f"%{tag}"}).scalar()
    db.rollback()
    assert n == 1
    assert kb == 2  # su área + la general


def test_creacion_asigna_departamento_y_bloquea_otro(db, dos_deptos):
    tag = dos_deptos["tag"]
    with department_scope(dos_deptos["a"]):
        ag = Agent(slug=f"dw2-{tag}", name="x", type="own", mode="reactive", status="prototipo", enabled=True,
                   reglas=[], response_config={}, routing_users=[], alcance=[])
        db.add(ag)
        db.flush()
        assert str(ag.department_id) == dos_deptos["a"]
        intruso = Agent(slug=f"dw3-{tag}", name="y", type="own", mode="reactive", status="prototipo", enabled=True,
                        reglas=[], response_config={}, routing_users=[], alcance=[], department_id=dos_deptos["b"])
        db.add(intruso)
        with pytest.raises(TenantContextError):
            db.flush()
    db.rollback()


def test_conocimiento_general_solo_lectura_para_no_admins(db, dos_deptos):
    from app.services.knowledge_access import _grant_from_area

    with department_scope(dos_deptos["a"]):
        gen = db.query(KnowledgeArea).filter(KnowledgeArea.slug == f"kb-gen-{dos_deptos['tag']}").one()
        own = db.query(KnowledgeArea).filter(KnowledgeArea.slug == f"kb-a-{dos_deptos['tag']}").one()
        assert _grant_from_area(gen, "write").level == "read"
        assert _grant_from_area(gen, "write", can_edit_general=True).level == "write"
        assert _grant_from_area(own, "write").level == "write"
    db.rollback()


def test_conocimiento_y_tools_no_cruzan_departamentos(db, dos_deptos):
    from app.services.knowledge_access import load_agent_knowledge_access
    from app.services.knowledge_area_service import create_area, ensure_agent_area_grant
    from app.services.knowledge_tools import KNOWLEDGE_LEER, KNOWLEDGE_LISTAR, execute_knowledge_tool

    tag = f"aislamiento-{_u()}"
    general_slug = f"general-{tag}"
    with department_scope(dos_deptos["a"]):
        area_a = create_area(db, {"slug": f"area-a-{tag}", "name": "Área A"})
        general = create_area(db, {"slug": general_slug, "name": "Área general", "general": True})
        agent = db.query(Agent).filter(Agent.slug == f"dw-{dos_deptos['tag']}").one()
        ensure_agent_area_grant(db, agent, area_a, access_level="read")
        ensure_agent_area_grant(db, agent, general, access_level="read")
        db.commit()
    with department_scope(dos_deptos["b"]):
        area_b = create_area(db, {"slug": f"area-b-{tag}", "name": "Área B"})
        area_b_path = area_b.path_prefix
        area_b_slug = area_b.slug
        db.commit()
    with system_scope():
        area_b_for_grant = db.query(KnowledgeArea).filter(KnowledgeArea.id == area_b.id).one()

    try:
        with department_scope(dos_deptos["a"]):
            agent = db.query(Agent).filter(Agent.slug == f"dw-{dos_deptos['tag']}").one()
            access = load_agent_knowledge_access(db, str(agent.id))
            assert set(access.areas) == {area_a.slug, general.slug}
            assert access.can_read(f"{area_a.path_prefix}documento.md")
            assert access.can_read(f"{general.path_prefix}documento.md")
            assert not access.can_read(f"{area_b_path}documento.md")

            listing = json.loads(execute_knowledge_tool(KNOWLEDGE_LISTAR, {"ruta": ""}, access))
            assert listing["ok"]
            assert area_b_slug not in {area["area"] for area in listing["areas"]}
            read = json.loads(
                execute_knowledge_tool(
                    KNOWLEDGE_LEER, {"ruta": f"{area_b_path}documento.md"}, access
                )
            )
            assert not read["ok"] and "No tienes acceso" in read["error"]
            listing_other = json.loads(
                execute_knowledge_tool(KNOWLEDGE_LISTAR, {"ruta": area_b_path}, access)
            )
            assert not listing_other["ok"] and "No tienes acceso" in listing_other["error"]

            ensure_agent_area_grant(db, agent, area_b_for_grant, access_level="read")
            db.commit()
            after_grant = load_agent_knowledge_access(db, str(agent.id))
            assert not after_grant.can_read(f"{area_b_path}documento.md")
    finally:
        db.rollback()
        with system_scope():
            general_area = db.query(KnowledgeArea).filter(KnowledgeArea.slug == general_slug).first()
            if general_area is not None:
                db.delete(general_area)
            db.commit()


# ─────────────────────────── mensajería entre departamentos ───────────────────────────


def test_mensaje_entre_departamentos_requiere_aprobacion(db, dos_deptos):
    from app.models.agent_bus import BusMessage
    from app.models.department import Department
    from app.services import agent_bus as BUS

    tag = dos_deptos["tag"]
    b_slug = db.get(Department, dos_deptos["b"]).slug
    with department_scope(dos_deptos["a"]):
        msg = BUS.publish(db, sender_kind="agente", sender_ref=f"dw-{tag}", sender_label="Agente a",
                          body="Necesito los datos de ventas", recipient=f"dw-{tag}@{b_slug}")
        db.commit()
        assert msg.status == BUS.MSG_PENDING_APPROVAL
        assert str(msg.target_department_id) == dos_deptos["b"]
        assert str(msg.department_id) == dos_deptos["a"]
        assert BUS.message_department(msg) == dos_deptos["b"]
        mid = str(msg.id)
    with department_scope(dos_deptos["b"]):
        assert db.query(BusMessage).filter(BusMessage.id == mid).count() == 1  # el destino lo ve
    other = None
    from app.services.department_service import create_department

    other = create_department(db, slug=f"c-{tag}", name="Depto C")
    db.commit()
    with department_scope(str(other.id)):
        assert db.query(BusMessage).filter(BusMessage.id == mid).count() == 0  # un tercero no
    db.rollback()
    db.query(BusMessage).filter(BusMessage.id == mid).delete()
    db.delete(db.get(Department, str(other.id)))
    db.commit()


# ─────────────────────────── API: contexto y cambio de departamento ───────────────────────────


def _ensure_super(db) -> None:
    from app.core.security import get_password_hash
    from app.models.role import Role
    from app.models.user import User

    role = db.query(Role).filter(Role.name == "super_admin").first()
    u = db.query(User).filter(User.email == SUPER_EMAIL).first()
    if u is None:
        u = User(email=SUPER_EMAIL, hashed_password=get_password_hash(SUPER_PWD), is_active=True, is_verified=True,
                 is_superadmin=True, role_id=role.id if role else None, first_name="Súper")
        db.add(u)
    u.is_superadmin, u.password_reset_required = True, False
    db.commit()


def _login(client, email: str, password: str) -> dict[str, str]:
    try:  # varias ejecuciones seguidas no deben toparse con el límite de intentos de login
        from app.core.security import get_redis_client

        redis_client = get_redis_client()
        if redis_client is not None:
            for k in redis_client.scan_iter(match="*login*"):
                redis_client.delete(k)
    except Exception:  # noqa: BLE001
        pass
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    csrf = r.headers.get("X-CSRF-Token") or client.cookies.get("csrf_token")
    return {"X-CSRF-Token": csrf}


def _login_superadmin(client) -> dict[str, str]:
    db = SessionLocal()
    try:
        _ensure_super(db)
    finally:
        db.close()
    return _login(client, SUPER_EMAIL, SUPER_PWD)


def _member(db, dept_id: str, level: str = "user"):
    from app.core.security import get_password_hash
    from app.models.role import Role
    from app.models.tenant import TenantMembership
    from app.models.user import User

    email = f"m{_u()}@example.com"
    role = db.query(Role).filter(Role.name == "operador").first() or db.query(Role).first()
    u = User(email=email, hashed_password=get_password_hash(SUPER_PWD), is_active=True, is_verified=True,
             role_id=role.id if role else None)
    db.add(u)
    db.flush()
    m = db.query(TenantMembership).filter(TenantMembership.tenant_id == current_tenant_id(),
                                          TenantMembership.user_id == u.id).first()
    if m is None:
        m = TenantMembership(tenant_id=current_tenant_id(), user_id=u.id, role_id=role.id if role else None,
                             is_active=True)
        db.add(m)
    m.department_id, m.level = dept_id, level
    db.commit()
    return u, email


def test_superadmin_cambia_de_departamento_y_el_resto_no(db, dos_deptos):
    from fastapi.testclient import TestClient

    from app.main import app
    from app.models.department import Department

    tag = dos_deptos["tag"]
    a_slug = db.get(Department, dos_deptos["a"]).slug
    b_slug = db.get(Department, dos_deptos["b"]).slug
    c = TestClient(app)
    h = _login_superadmin(c)
    ctx = c.get("/api/contexto", headers=h).json()
    assert ctx["is_superadmin"] and ctx["can_switch"]
    assert {a_slug, b_slug} <= {d["slug"] for d in ctx["departments"]}
    r = c.post("/api/contexto/cambiar", json={"department": b_slug}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["department"]["color"] == "#0000AA"
    ctx = c.get("/api/contexto", headers=h).json()
    assert ctx["department"]["slug"] == b_slug
    agents = c.get("/api/platform/agents", headers=h).json()
    assert [a["name"] for a in agents if a["slug"] == f"dw-{tag}"] == ["Agente b"]

    # una persona del depto A: siempre en A, aunque pida B
    user, email = _member(db, dos_deptos["a"])
    try:
        c2 = TestClient(app)
        h2 = _login(c2, email, SUPER_PWD)
        h2["X-CWP-Department"] = b_slug
        ctx2 = c2.get("/api/contexto", headers=h2).json()
        assert ctx2["department"]["slug"] == a_slug and not ctx2["can_switch"]
        assert c2.post("/api/contexto/cambiar", json={"department": b_slug}, headers=h2).status_code == 403
        assert c2.post("/api/departamentos", json={"slug": f"x-{tag}", "name": "X"}, headers=h2).status_code == 403
    finally:
        db.rollback()
        from app.models.tenant import TenantMembership
        from app.models.user import User

        db.query(TenantMembership).filter(TenantMembership.user_id == user.id).delete()
        db.query(User).filter(User.id == user.id).delete()
        db.commit()


def test_marca_de_empresa_y_color_de_departamento(db, dos_deptos):
    from fastapi.testclient import TestClient

    from app.main import app
    from app.models.tenant import Tenant

    c = TestClient(app)
    h = _login_superadmin(c)
    logo = "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciLz4="
    t = db.get(Tenant, current_tenant_id())
    before = (t.logo, t.brand_color)
    try:
        r = c.put("/api/departamentos/marca", json={"logo": logo, "brand_color": "#123456"}, headers=h)
        assert r.status_code == 200, r.text
        assert c.get("/api/contexto", headers=h).json()["tenant"]["logo"].startswith("data:image/svg+xml")
        bad = c.put("/api/departamentos/marca",
                    json={"logo": "data:image/svg+xml;base64,PHN2ZyBvbmxvYWQ9ImFsZXJ0KDEpIi8+"}, headers=h)
        assert bad.status_code == 400  # SVG con código activo
        r = c.patch(f"/api/departamentos/{dos_deptos['a']}", json={"color": "#00FF00", "label": "ROTULO"}, headers=h)
        assert r.status_code == 200 and r.json()["color"] == "#00FF00" and r.json()["label"] == "ROTULO"
        assert c.patch(f"/api/departamentos/{dos_deptos['a']}", json={"color": "verde"}, headers=h).status_code == 400
    finally:
        db.rollback()
        t = db.get(Tenant, current_tenant_id())
        t.logo, t.brand_color = before
        db.commit()


def test_presupuesto_diario_de_departamento_en_api(db, dos_deptos):
    from fastapi.testclient import TestClient

    from app.main import app
    from app.models.tenant import TenantMembership
    from app.models.user import User

    client = TestClient(app)
    headers = _login_superadmin(client)
    ref = dos_deptos["a"]
    response = client.patch(
        f"/api/departamentos/{ref}", json={"presupuesto_diario_cents": 125}, headers=headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["presupuesto_diario_cents"] == 125
    listed = client.get("/api/departamentos", headers=headers)
    assert next(d for d in listed.json() if d["id"] == ref)["presupuesto_diario_cents"] == 125
    assert client.patch(
        f"/api/departamentos/{ref}", json={"presupuesto_diario_cents": -1}, headers=headers
    ).status_code == 422

    user, email = _member(db, ref)
    try:
        user_client = TestClient(app)
        user_headers = _login(user_client, email, SUPER_PWD)
        forbidden = user_client.patch(
            f"/api/departamentos/{ref}", json={"presupuesto_diario_cents": 200}, headers=user_headers
        )
        assert forbidden.status_code == 403
    finally:
        db.rollback()
        db.query(TenantMembership).filter(TenantMembership.user_id == user.id).delete()
        db.query(User).filter(User.id == user.id).delete()
        db.commit()


# ─────────────────────────── runtime 24/7 ───────────────────────────


def test_cuotas_concurrencia_y_presupuesto(db):
    from app.models.llm_usage import LlmUsageEvent
    from app.models.tenant import Tenant
    from app.services import runtime_quota as Q

    tid = current_tenant_id()
    t = db.get(Tenant, tid)
    before = (t.max_concurrent_agents, t.daily_llm_budget_cents, t.agents_paused)
    try:
        Q.set_limits(db, tid, max_concurrent=1, daily_budget_cents=50)
        assert Q.acquire(tid)
        assert not Q.acquire(tid) and not Q.has_capacity(tid)
        Q.release(tid)
        assert Q.has_capacity(tid)
        db.add(LlmUsageEvent(surface="chat", prompt_tokens=1, completion_tokens=1, total_tokens=2, latency_ms=1,
                             estimated_cost=1.0, currency="USD"))
        db.commit()
        reason = Q.enforce_budget(db, tid)
        assert reason and "límite diario" in reason
        assert Q.limits(tid)[2] is True and not Q.acquire(tid)
        # al vencer la pausa se reanuda sola
        with system_scope():
            tt = db.get(Tenant, tid)
            tt.paused_until = datetime.utcnow() - timedelta(minutes=1)
            tt.daily_llm_budget_cents = 0
            db.commit()
        Q.invalidate(tid)
        Q.enforce_budget(db, tid)
        assert Q.limits(tid)[2] is False
    finally:
        db.rollback()
        db.query(LlmUsageEvent).filter(LlmUsageEvent.estimated_cost == 1.0, LlmUsageEvent.surface == "chat",
                                       LlmUsageEvent.total_tokens == 2).delete()
        with system_scope():
            tt = db.get(Tenant, tid)
            tt.max_concurrent_agents, tt.daily_llm_budget_cents, tt.agents_paused = before
            tt.paused_reason = tt.paused_until = None
            db.commit()
        Q.invalidate(tid)


def _add_department_usage(db, department_id: str, cost: float, request_id: str) -> None:
    from app.models.llm_usage import LlmUsageEvent

    with department_scope(department_id):
        db.add(
            LlmUsageEvent(
                surface="chat",
                prompt_tokens=1,
                completion_tokens=1,
                total_tokens=2,
                latency_ms=1,
                estimated_cost=cost,
                currency="USD",
                request_id=request_id,
            )
        )
        db.flush()


def _set_department_budget(db, department_id: str, budget: int | None) -> None:
    from app.models.department import Department

    with system_scope():
        department = db.get(Department, department_id)
        department.settings = (
            {**(department.settings or {}), "presupuesto_diario_cents": budget}
            if budget is not None
            else {}
        )
        db.commit()


def _delete_department_usage(db, prefix: str) -> None:
    from app.models.llm_usage import LlmUsageEvent

    with system_scope():
        db.query(LlmUsageEvent).filter(LlmUsageEvent.request_id.like(f"{prefix}%")).delete(
            synchronize_session=False
        )
        db.commit()


def test_cuota_diaria_se_aplica_por_departamento(db, dos_deptos, monkeypatch):
    from app.services import runtime_quota as Q

    tag = f"dept-quota-{_u()}"
    _set_department_budget(db, dos_deptos["a"], 50)
    _set_department_budget(db, dos_deptos["b"], 50)
    _add_department_usage(db, dos_deptos["a"], 0.60, f"{tag}-a")
    db.commit()
    monkeypatch.setattr(Q, "_notify_admins", lambda *args, **kwargs: None)
    try:
        assert Q.department_spend_today_cents(db, dos_deptos["tid"], dos_deptos["a"]) == 60
        assert Q.department_over_budget(db, dos_deptos["tid"], dos_deptos["a"])
        assert Q.department_over_budget(db, dos_deptos["tid"], dos_deptos["b"]) is None
    finally:
        _delete_department_usage(db, tag)


def test_gasto_de_otro_departamento_no_cuenta_para_la_cuota(db, dos_deptos):
    from app.services import runtime_quota as Q

    tag = f"dept-quota-{_u()}"
    _set_department_budget(db, dos_deptos["a"], 50)
    _add_department_usage(db, dos_deptos["b"], 0.60, f"{tag}-b")
    db.commit()
    try:
        assert Q.department_spend_today_cents(db, dos_deptos["tid"], dos_deptos["a"]) == 0
        assert Q.department_over_budget(db, dos_deptos["tid"], dos_deptos["a"]) is None
    finally:
        _delete_department_usage(db, tag)


def test_presupuesto_cero_o_ausente_no_pausa(db, dos_deptos):
    from app.services import runtime_quota as Q

    _set_department_budget(db, dos_deptos["a"], 0)
    _set_department_budget(db, dos_deptos["b"], None)
    assert Q.department_over_budget(db, dos_deptos["tid"], dos_deptos["a"]) is None
    assert Q.department_over_budget(db, dos_deptos["tid"], dos_deptos["b"]) is None
    assert Q.department_status(db, dos_deptos["tid"], dos_deptos["b"]) == {
        "presupuesto_diario_cents": 0,
        "gasto_hoy_cents": 0,
        "en_pausa": False,
    }


def test_aviso_de_cuota_departamental_se_deduplica_en_el_dia(db, dos_deptos):
    from app.models.agent_bus import AgentNotice
    from app.services import runtime_quota as Q

    tag = f"dept-quota-{_u()}"
    dedupe_key = f"quota:{dos_deptos['a']}:{datetime.utcnow().date().isoformat()}"
    _set_department_budget(db, dos_deptos["a"], 50)
    _add_department_usage(db, dos_deptos["a"], 0.60, f"{tag}-a")
    db.commit()
    try:
        assert Q.department_over_budget(db, dos_deptos["tid"], dos_deptos["a"])
        assert Q.department_over_budget(db, dos_deptos["tid"], dos_deptos["a"])
        with system_scope():
            assert (
                db.query(AgentNotice)
                .filter(AgentNotice.dedupe_key == dedupe_key)
                .count()
                == 1
            )
    finally:
        with system_scope():
            db.query(AgentNotice).filter(AgentNotice.dedupe_key == dedupe_key).delete(
                synchronize_session=False
            )
            db.commit()
        _delete_department_usage(db, tag)


def test_ticker_omite_departamento_sobre_cuota(db, dos_deptos, monkeypatch):
    import time

    from app.services import run_ticker as ticker
    from app.services import runtime_quota as Q

    tag = f"dept-quota-{_u()}"
    _set_department_budget(db, dos_deptos["a"], 50)
    _add_department_usage(db, dos_deptos["a"], 0.60, f"{tag}-a")
    db.commit()
    despertados: list[str] = []
    programadas: list[str] = []

    def cada_departamento(fn, **kwargs):
        for department_id in (dos_deptos["a"], dos_deptos["b"]):
            with department_scope(department_id):
                fn(db, dos_deptos["tid"], department_id)

    monkeypatch.setattr("app.services.department_service.run_for_each_department", cada_departamento)
    monkeypatch.setattr("app.services.tenant_service.run_for_each_tenant", lambda fn: None)
    monkeypatch.setattr(Q, "limits", lambda tenant_id: (3, 0, False))
    monkeypatch.setattr(Q, "_notify_admins", lambda *args, **kwargs: None)
    monkeypatch.setattr("app.services.agent_run_service.wake_due_runs",
                        lambda _db: despertados.append(current_department_id()) or 0)
    monkeypatch.setattr("app.services.scheduled_tasks.fire_due_tasks",
                        lambda _db: programadas.append(current_department_id()))
    monkeypatch.setattr("app.services.case_service.dispatch_pending", lambda _db: None)
    monkeypatch.setattr("app.services.agent_bus.dispatch_pending", lambda _db: None)
    monkeypatch.setattr("app.services.discovery.pipeline.tick", lambda _db: None)
    monkeypatch.setattr(ticker, "_last_purge_at", time.monotonic())
    monkeypatch.setattr(ticker, "_heartbeat", lambda: None)
    try:
        ticker._tick_once()
        assert despertados == [dos_deptos["b"]]
        assert programadas == [dos_deptos["b"]]
    finally:
        _delete_department_usage(db, tag)


def test_tipos_de_tarea_cola_y_evento():
    from app.services import scheduled_tasks as S

    assert S.task_kind({"cron": "0 8 * * 1-5"}) == "cron"
    assert S.task_kind({"cada_min": 10}) == "cola"
    assert S.task_kind({"evento": {"mcp": "gmail", "tool": "x"}, "cada_min": 5}) == "evento"
    now = datetime(2026, 10, 19, 10, 17, 30)
    assert S.interval_due(15, now) == datetime(2026, 10, 19, 10, 15)
    assert "cola continua" in S.describe_task({"cada_min": 10})
    with pytest.raises(S.ScheduleError):
        S.validate_event({"mcp": "gmail"})


def test_ticker_recorre_departamentos(db, dos_deptos, monkeypatch):
    from app.services import department_service as DS

    seen: list[tuple[str, str]] = []
    DS.run_for_each_department(lambda _db, tid, did: seen.append((tid, did)))
    assert (dos_deptos["tid"], dos_deptos["a"]) in seen and (dos_deptos["tid"], dos_deptos["b"]) in seen


def test_tenant_scope_conserva_departamento_en_la_misma_empresa(dos_deptos):
    from app.core.tenancy import current_department_id

    tid = dos_deptos["tid"]
    with tenant_scope(tid, dos_deptos["a"]):
        with tenant_scope(tid):
            assert current_department_id() == dos_deptos["a"]
    with tenant_scope(tid, dos_deptos["a"]), system_scope():
        assert current_department_id() is None
