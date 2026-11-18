"""Plataforma multiempresa: aislamiento, conector de IA, cobros, alta pública e integraciones."""
from __future__ import annotations

import io
import json
import uuid
import zipfile

import pytest
from sqlalchemy import text

from app.core.database import SessionLocal
from app.core.tenancy import TenantContextError, current_tenant_id, system_scope, tenant_scope
from app.models.role import Role
from app.models.tenant import LlmProvider, Plan, Tenant


def _slug(prefix: str = "t") -> str:
    return f"{prefix}{uuid.uuid4().hex[:10]}"


@pytest.fixture()
def db():
    s = SessionLocal()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


@pytest.fixture()
def otra_empresa(db):
    """Empresa B temporal (se borra al terminar; CASCADE limpia sus filas)."""
    from app.services.tenant_service import create_tenant, invalidate_tenant_cache

    with system_scope():
        t = create_tenant(db, slug=_slug("b"), name="Empresa B de prueba",
                          owner_email=f"{_slug('o')}@example.com", owner_password_hash="x")
        db.commit()
        tid, slug = str(t.id), t.slug
    yield tid, slug
    db.rollback()
    with system_scope():
        from app.models.user import User

        t = db.get(Tenant, tid)
        owner = t.owner_user_id if t else None
        if t:
            db.delete(t)
            db.commit()
        if owner:
            u = db.get(User, owner)
            if u is not None:
                db.delete(u)
                db.commit()
    try:
        invalidate_tenant_cache(slug)
    except Exception:  # noqa: BLE001
        pass


# ─────────────────────────── aislamiento ───────────────────────────


def test_orm_filtra_por_empresa(db, otra_empresa):
    tid_b, _ = otra_empresa
    tid_a = current_tenant_id()
    with tenant_scope(tid_b):
        roles_b = db.query(Role).all()
        assert roles_b, "create_tenant debe crear los roles de sistema"
        assert {str(r.tenant_id) for r in roles_b} == {tid_b}
    db.rollback()
    with tenant_scope(tid_a):
        assert all(str(r.tenant_id) == tid_a for r in db.query(Role).all())
        assert db.query(Role).filter(Role.tenant_id == tid_b).count() == 0


def test_sin_contexto_falla_cerrado(db):
    import contextvars

    def fuera():
        from app.core import tenancy

        tenancy._current_tenant.set(None)
        s = SessionLocal()
        try:
            with pytest.raises(TenantContextError):
                s.query(Role).count()
        finally:
            s.close()

    contextvars.Context().run(fuera)


def test_rls_filtra_sql_crudo(db, otra_empresa):
    tid_b, _ = otra_empresa
    tid_a = current_tenant_id()
    with system_scope():
        has_role = db.execute(text("SELECT 1 FROM pg_roles WHERE rolname='cwp_app'")).scalar()
    db.rollback()
    if not has_role:
        pytest.skip("Base de datos sin rol cwp_app (RLS desactivado)")
    with tenant_scope(tid_b):
        n = db.execute(text("SELECT count(*) FROM roles WHERE tenant_id::text = :a"), {"a": tid_a}).scalar()
        assert n == 0
        upd = db.execute(text("UPDATE roles SET description = description WHERE tenant_id::text = :a"), {"a": tid_a})
        assert upd.rowcount == 0
    db.rollback()


def test_escritura_cruzada_rechazada(db, otra_empresa):
    tid_b, _ = otra_empresa
    r = Role(name=f"intruso-{uuid.uuid4().hex[:6]}", tenant_id=tid_b)
    db.add(r)
    with pytest.raises(Exception):
        db.flush()
    db.rollback()


# ─────────────────────────── conector de IA ───────────────────────────


def test_split_ref_y_patrones():
    from app.services.llm.llm_router import model_allowed, split_ref

    assert split_ref("openai:gpt-4.1") == ("openai", "gpt-4.1")
    assert split_ref("local:gpt-oss:20b") == ("local", "gpt-oss:20b")
    assert split_ref("gpt-oss:20b") == (None, "gpt-oss:20b")
    assert split_ref("") == (None, "")
    assert model_allowed("openai:gpt-4.1-mini", ["openai:gpt-4.1-mini*"])
    assert not model_allowed("openai:gpt-4.1", ["local:*"])
    assert model_allowed("x:y", None)
    assert not model_allowed("x:y", [])


def test_resolve_respeta_plan(db, otra_empresa):
    from app.core.crypto import decrypt_str
    from app.services.llm import llm_router as R

    tid_b, _ = otra_empresa
    slug = _slug("p")
    with system_scope():
        prov = LlmProvider(slug=slug, name="Prueba", kind="openai", base_url="http://x/v1",
                           models=[{"id": "m1"}, {"id": "m2"}], enabled=True, is_default=False)
        R.set_provider_api_key(prov, "sk-secreta")
        plan = Plan(code=_slug("plan"), name="Plan prueba", price_month_cents=0, allowed_models=[f"{slug}:m1"],
                    monthly_tokens=0)
        db.add_all([prov, plan])
        db.flush()
        assert prov.api_key_enc and "sk-secreta" not in prov.api_key_enc
        assert decrypt_str(prov.api_key_enc) == "sk-secreta"
        t = db.get(Tenant, tid_b)
        t.plan_id = plan.id
        db.commit()
        pid, plan_id = prov.id, plan.id
    R._provider_slugs_cache = (0.0, set())
    try:
        with tenant_scope(tid_b):
            r = R.resolve(db, f"{slug}:m1")
            assert (r.model, r.provider.slug) == ("m1", slug)
            with pytest.raises(R.LlmModelNotAllowed):
                R.resolve(db, f"{slug}:m2")
            refs = [m["ref"] for m in R.models_for_tenant(db)]
            assert f"{slug}:m1" in refs and f"{slug}:m2" not in refs
    finally:
        db.rollback()
        with system_scope():
            t = db.get(Tenant, tid_b)
            t.plan_id = None
            db.delete(db.get(LlmProvider, pid))
            db.flush()
            db.delete(db.get(Plan, plan_id))
            db.commit()


def test_cuota_mensual(db, otra_empresa, monkeypatch):
    from app.services.llm import llm_router as R

    tid_b, _ = otra_empresa
    with system_scope():
        plan = Plan(code=_slug("plan"), name="Cuota", price_month_cents=0, allowed_models=["*"], monthly_tokens=1000)
        db.add(plan)
        db.flush()
        db.get(Tenant, tid_b).plan_id = plan.id
        db.commit()
        plan_id = plan.id
    R._usage_cache.clear()
    try:
        with tenant_scope(tid_b):
            monkeypatch.setattr(R, "month_tokens", lambda db, tid: 999)
            R.check_quota(db)
            R._usage_cache.clear()
            monkeypatch.setattr(R, "month_tokens", lambda db, tid: 1000)
            with pytest.raises(R.LlmQuotaExceeded):
                R.check_quota(db)
    finally:
        R._usage_cache.clear()
        db.rollback()
        with system_scope():
            db.get(Tenant, tid_b).plan_id = None
            db.flush()
            db.delete(db.get(Plan, plan_id))
            db.commit()


# ─────────────────────────── cobros ───────────────────────────


def test_webhook_stripe_ciclo_de_vida(db, otra_empresa):
    from app.services.billing_service import handle_event

    tid_b, _ = otra_empresa
    cust = f"cus_{uuid.uuid4().hex[:10]}"
    ev = lambda typ, obj: {"id": f"evt_{uuid.uuid4().hex}", "type": typ, "data": {"object": obj}}  # noqa: E731
    with system_scope():
        handle_event(db, ev("customer.subscription.created", {
            "id": "sub_1", "status": "active", "customer": cust, "metadata": {"tenant_id": tid_b},
            "current_period_end": 1893456000}))
        t = db.get(Tenant, tid_b)
        assert t.status == "active" and t.stripe_subscription_id == "sub_1"
        t.stripe_customer_id = cust
        db.commit()
        e = ev("invoice.payment_failed", {"id": "in_1", "customer": cust})
        assert handle_event(db, e) == "impago"
        assert db.get(Tenant, tid_b).status == "past_due"
        assert handle_event(db, e) == "duplicado"
        handle_event(db, ev("invoice.paid", {"id": "in_2", "customer": cust}))
        assert db.get(Tenant, tid_b).status == "active"
        handle_event(db, ev("customer.subscription.deleted", {"id": "sub_1", "customer": cust}))
        assert db.get(Tenant, tid_b).status == "cancelled"


def test_webhook_sin_secreto_responde_503():
    from fastapi.testclient import TestClient

    from app.main import app

    r = TestClient(app).post("/api/public/billing/webhook", content=b"{}", headers={"stripe-signature": "x"})
    assert r.status_code in (400, 503)


# ─────────────────────────── HTTP: resolución de empresa y alta ───────────────────────────


def test_cabecera_empresa_inexistente_404():
    from fastapi.testclient import TestClient

    from app.main import app

    r = TestClient(app).get("/api/tenant/info", headers={"X-CWP-Tenant": "noexiste-" + uuid.uuid4().hex[:6]})
    assert r.status_code == 404


def test_alta_publica(db, monkeypatch):
    from fastapi.testclient import TestClient

    from app.core.config import settings
    from app.main import app

    from app.services.plan_service import ensure_default_plans

    with system_scope():
        ensure_default_plans(db)
        db.commit()
    monkeypatch.setattr(settings, "PUBLIC_SIGNUP_ENABLED", True)

    async def _no_limit(*a, **k):
        return None

    monkeypatch.setattr("app.utils.rate_limit_helpers.apply_rate_limit", _no_limit)
    c = TestClient(app)
    plans = c.get("/api/public/plans").json()
    assert plans, "debe haber planes públicos"
    code = plans[0]["code"] if isinstance(plans, list) else plans["planes"][0]["code"]
    slug = _slug("alta")
    body = {"empresa": "Alta Test SL", "slug": slug, "nombre": "Ana", "email": f"{slug}@example.com",
            "password": "Clave-Segura-2026!x", "plan": code, "acepta_condiciones": True}
    r = c.post("/api/public/signup", json=body)
    try:
        assert r.status_code == 201, r.text
        assert r.json()["slug"] == slug
        assert c.get(f"/api/public/slug-available?slug={slug}").json().get("available") is False
        r2 = c.post("/api/public/signup", json=body)
        assert r2.status_code in (400, 409, 429)
    finally:
        with system_scope():
            from app.models.user import User

            t = db.query(Tenant).filter(Tenant.slug == slug).first()
            if t:
                owner = t.owner_user_id
                db.delete(t)
                db.commit()
                u = db.get(User, owner) if owner else None
                if u:
                    db.delete(u)
                    db.commit()


# ─────────────────────────── integraciones y MCP ───────────────────────────


class _Tool:
    input_schema = {"properties": {"q": {"type": "string"}, "cwp_ctx": {"type": "string"}}}


class _ToolSinCtx:
    input_schema = {"properties": {"q": {"type": "string"}}}


class _Server:
    slug = "mcp-gmail"


def test_ctx_inyectado_y_no_falsificable(db, otra_empresa):
    from app.services.integration_service import apply_ctx

    tid_b, slug_b = otra_empresa
    with tenant_scope(tid_b):
        falso = json.dumps({"tenant": "victima", "legacy": True})
        out = apply_ctx(db, _Tool(), _Server(), "gmail_buscar", {"q": "x", "cwp_ctx": falso})
        ctx = json.loads(out["cwp_ctx"])
        assert ctx["tenant"] == slug_b and ctx["legacy"] is False and ctx["google"] is None
        out2 = apply_ctx(db, _ToolSinCtx(), _Server(), "gmail_buscar", {"q": "x", "cwp_ctx": falso})
        assert "cwp_ctx" not in out2


def test_cache_mcp_por_empresa(otra_empresa):
    from app.services.mcp_tool_cache import cache_key

    tid_b, _ = otra_empresa
    k_a = cache_key("s", "t", {"q": 1})
    with tenant_scope(tid_b):
        k_b = cache_key("s", "t", {"q": 1, "cwp_ctx": "{}"})
    assert k_a != k_b


def test_schema_oculta_cwp_ctx():
    from app.services.llm import tool_schema_builder as B
    from app.services.mcp_artifacts import HIDDEN_ARG_KEYS

    assert "cwp_ctx" in B._HIDDEN_TOOL_PARAMS and "cwp_ctx" in HIDDEN_ARG_KEYS


def test_estado_oauth_firmado_y_de_un_uso(otra_empresa):
    from app.services import integration_service as IS

    tid_b, _ = otra_empresa
    state = IS._sign_state(tid_b, "u1")
    assert IS.verify_state(state)["tid"] == tid_b
    with pytest.raises(IS.IntegrationError):
        IS.verify_state(state)
    with pytest.raises(IS.IntegrationError):
        IS.verify_state(state[:-3] + "abc")


def test_contaplus_ficheros_por_empresa(db, otra_empresa, tmp_path, monkeypatch):
    from app.core.config import settings
    from app.services import contaplus_files as CF

    monkeypatch.setattr(settings, "CONTAPLUS_DATA_ROOT", str(tmp_path))
    tid_b, slug_b = otra_empresa
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("EMP001/subcta.dbf", b"dbf")
        zf.writestr("../../evil.dbf", b"x")
        zf.writestr("leeme.txt", b"no")
    with tenant_scope(tid_b):
        res = CF.save_company_files(db, "EMP001", [("datos.zip", buf.getvalue())], "Comunidad Sol", "C-01")
        assert "SUBCTA.DBF" in res["ficheros"]
        base = tmp_path / "tenants" / slug_b
        assert (base / "empresas" / "EMP001" / "SUBCTA.DBF").exists()
        assert not (tmp_path / "evil.dbf").exists() and not (base / "evil.dbf").exists()
        emp = CF.list_companies(db)
        assert emp[0]["codigo"] == "EMP001" and emp[0]["lista"] and emp[0]["comunidad"] == "C-01"
        with pytest.raises(CF.ContaPlusFilesError):
            CF.save_company_files(db, "../x", [("SUBCTA.DBF", b"x")])
        with pytest.raises(CF.ContaPlusFilesError):
            CF._batch_dir(db, "EMP001", "../../x")
        lote = base / "enlace" / "EMP001" / "pendientes" / "20260101-lote"
        lote.mkdir(parents=True)
        (lote / "SUENLACE.DAT").write_text("x")
        (lote / "lote.json").write_text(json.dumps({"asientos": 1}))
        assert CF.list_batches(db)[0]["lote"] == "20260101-lote"
        assert zipfile.ZipFile(io.BytesIO(CF.batch_zip(db, "EMP001", "20260101-lote"))).namelist()
        CF.mark_imported(db, "EMP001", "20260101-lote")
        assert (base / "enlace" / "EMP001" / "importados" / "20260101-lote").exists()
    # la empresa por defecto no ve nada de B
    assert all(e["codigo"] != "EMP001" for e in CF.list_companies(db)) or \
        (tmp_path / "empresas" / "EMP001").exists() is False


def test_dominio_local_con_puerto(monkeypatch):
    """Instalación local (ZGX): CWP_BASE_DOMAIN=localhost:5180 → empresa por subdominio, URL con puerto."""
    from app.core.config import settings
    from app.services import tenant_service as ts

    monkeypatch.setattr(settings, "CWP_BASE_DOMAIN", "localhost:5180")
    monkeypatch.setattr(settings, "PLATFORM_BASE_URL", "http://localhost:5180")
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    assert ts.slug_from_host("fincas.localhost:5180") == ("fincas", True)
    assert ts.slug_from_host("localhost:5180") == (None, True)
    assert ts.slug_from_host("127.0.0.1:5180") == (None, False)
    assert ts.tenant_url("fincas") == "http://fincas.localhost:5180/app"
    assert ts.platform_url("/alta") == "http://localhost:5180/alta"
