"""CWP 3.0 Spider: ingesta, privacidad, clasificación, minería, hallazgos, propuestas y puertas."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from app.core.database import SessionLocal
from app.models.agent import Agent
from app.models.discovery import (
    DiscoveryActor,
    DiscoveryActorKey,
    DiscoveryArtifact,
    DiscoveryCampaign,
    DiscoveryCase,
    DiscoveryEvent,
    DiscoveryFinding,
    DiscoveryOpportunity,
    DiscoverySource,
    TransformationEvaluation,
    TransformationProposal,
)
from app.services.discovery import classify, mining, pipeline, proposals
from app.services.discovery.common import actor_hash, find_keys, compile_keys, redact
from app.services.discovery.ingest import exclusion_reason, ingest_items, noise_reason, sync_campaign
from app.services.discovery.sources.base import RawEvent, RawItem
from app.services.discovery.sources.demo import generate


@pytest.fixture()
def db():
    s = SessionLocal()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


@pytest.fixture()
def admin(db):
    from tests.test_agents_crud import _make_user

    return _make_user(db, f"spider-{uuid.uuid4().hex[:6]}@example.com")


@pytest.fixture()
def demo(db, admin):
    """Campaña de demostración completa, analizada sin LLM (fixture compartida por varios tests)."""
    from app.services.discovery.demo_flow import run_demo

    res = run_demo(db, admin, casos=120, dias=100, mejora_desde_dias=20, etiquetas=40, con_propuestas=False)
    camp = db.get(DiscoveryCampaign, res["campana_id"])
    yield camp, res
    db.rollback()
    for p in db.query(TransformationProposal).filter(TransformationProposal.campaign_id == camp.id):
        if p.draft_agent_id:
            from app.services.agent_catalog_service import delete_agent

            ag = db.get(Agent, p.draft_agent_id)
            db.delete(p)
            db.commit()
            if ag is not None:
                delete_agent(db, ag)
    camp = db.get(DiscoveryCampaign, res["campana_id"])
    if camp is not None:
        pipeline.delete_campaign(db, camp)
        db.commit()


# ─────────────────────────── utilidades puras ───────────────────────────


def test_actor_hash_por_empresa_y_redaccion():
    assert actor_hash("t1", "Ana@Empresa.es") == actor_hash("t1", "ana@empresa.es")
    assert actor_hash("t1", "ana@empresa.es") != actor_hash("t2", "ana@empresa.es")
    t = redact("Factura de ana@empresa.es tel 612 345 678 NIF 12345678Z")
    assert "ana@" not in t and "612" not in t and "12345678Z" not in t


def test_claves_de_correlacion():
    pats = compile_keys({"claves_correlacion": [{"nombre": "factura", "patron": r"F-\d{4}-\d{4}"}]})
    keys = find_keys(pats, "RV: Factura F-2026-0881 en FIN-1187")
    assert "factura:F-2026-0881" in keys and "jira:FIN-1187" in keys


def test_demo_determinista_y_con_verdad():
    now = datetime(2026, 10, 1, 12, 0)
    a = generate({"casos": 30, "dias": 60, "seed": 3}, now=now)
    b = generate({"casos": 30, "dias": 60, "seed": 3}, now=now)
    assert [i.external_id for i in a] == [i.external_id for i in b]
    assert all((i.meta or {}).get("gt") for i in a)
    assert any(i.kind == "issue" for i in a) and any(i.title == "Control_facturas_2026.xlsx" for i in a)


def test_exclusiones_y_ruido():
    priv = RawItem(external_id="x", kind="email", title="Baja laboral - documentación personal")
    assert exclusion_reason(priv, {}) == "asunto_privado"
    excl = RawItem(external_id="y", kind="email", title="Hola", mailbox="dpo@empresa.es")
    assert exclusion_reason(excl, {"exclusiones": {"buzones": ["dpo@empresa.es"]}}) == "buzon_excluido"
    news = RawItem(external_id="z", kind="email", title="Boletín", meta={"headers": {"list_unsubscribe": True}})
    assert noise_reason(news) == "lista_distribucion"
    bot = RawItem(external_id="w", kind="email", title="x",
                  events=[RawEvent(ts=datetime.utcnow(), action="envia", actor_email="noreply@x.com")])
    assert noise_reason(bot) == "remitente_sistema"


def test_reglas_y_modelo():
    rules = classify.load_rules(SimpleNamespace(rules_yaml=None))
    assert classify.apply_rules(rules, {"tipo": "issue"})[0] == "estado"
    assert classify.apply_rules(rules, {"tipo": "fichero", "versiones": 40, "editores": 3, "extension": "xlsx"})[0] == "produccion"
    assert classify.apply_rules(rules, {"tipo": "email", "accion": "responde"})[0] == "coordinacion"
    with pytest.raises(ValueError):
        classify.validate_rules_yaml("- {clase: inventada, si: {tipo: email}}")
    samples = [(["tipo=email", "w=hola"], "coordinacion"), (["tipo=adjunto", "extension=pdf"], "entregable")] * 15
    model = classify.train_model(samples, epochs=20)
    assert classify.predict(model, ["tipo=adjunto", "extension=pdf"])[0] == "entregable"


def test_mapeo_de_estados_a_pasos():
    assert mining.name_score("Contabilizada", "Contabilización") > mining.name_score("Contabilizada", "Validación contra albarán")
    assert mining.name_match("Pagada", "Pago")
    assert mining.name_match("Aprobada", "Aprobación del gasto")


# ─────────────────────────── ingesta y privacidad ───────────────────────────


def test_ingesta_idempotente_y_seudonimizada(db, admin):
    camp = DiscoveryCampaign(name="Ingesta test", owner_user_id=admin.id,
                             scope={"claves_correlacion": [{"nombre": "factura", "patron": r"F-\d{4}-\d{4}"}],
                                    # Sin dominios internos la ingesta deriva los dominios de las
                                    # personas del organigrama; en una BD vacía todo sería «interno»
                                    # y el evento no quedaría marcado como externo.
                                    "dominios_internos": ["empresa.es"]})
    db.add(camp)
    db.flush()
    src = DiscoverySource(campaign_id=camp.id, kind="demo", name="t", config={})
    db.add(src)
    db.flush()
    ts = datetime.utcnow() - timedelta(days=1)
    item = RawItem(external_id=f"m-{uuid.uuid4().hex}", kind="email", title="Factura F-2026-0001 de pepe@proveedor.es",
                   events=[RawEvent(ts=ts, action="envia", actor_email="pepe@proveedor.es",
                                    recipients=["facturas@empresa.es"])])
    try:
        ingest_items(db, camp, src, [item])
        ingest_items(db, camp, src, [item])
        arts = db.query(DiscoveryArtifact).filter(DiscoveryArtifact.campaign_id == camp.id).all()
        evs = db.query(DiscoveryEvent).filter(DiscoveryEvent.campaign_id == camp.id).all()
        assert len(arts) == 1 and len(evs) == 1
        assert "pepe@" not in (arts[0].title or "") and "factura:F-2026-0001" in arts[0].keys
        actor = db.get(DiscoveryActor, evs[0].actor_id)
        assert actor.pseudonym.startswith("A-") and "pepe" not in actor.actor_hash
        key = db.get(DiscoveryActorKey, actor.id)
        assert key.email_enc and "pepe" not in key.email_enc
        assert evs[0].external is True
    finally:
        db.rollback()


# ─────────────────────────── recorrido completo ───────────────────────────


def test_demo_completa_hallazgos_y_oportunidades(db, demo):
    camp, res = demo
    assert res["sincronizacion"][0]["ok"]
    assert res["sincronizacion"][0]["excluidos"] == 5          # correos privados
    assert res["calidad"]["supera_puerta"]
    analysis = camp.stats["analisis"]
    fac = next(a for a in analysis.values() if a.get("codigo") == "FAC-PROV")
    steps = {s["key"]: s for s in fac["pasos"]}
    assert steps["validacion"]["fuera_de_sistema_pct"] >= 0.5
    assert steps["aprobacion"]["fuera_de_sistema_pct"] >= 0.4
    assert 0.1 <= steps["contabilizacion"]["omitido_pct"] <= 0.4
    assert fac["registro_oficial_p50_s"] >= 86400
    kinds = {f.kind for f in db.query(DiscoveryFinding).filter(DiscoveryFinding.campaign_id == camp.id)}
    assert {"registro_tardio", "sombra", "desvio", "no_documentado", "herramienta_sombra"} <= kinds
    cal = [f for f in db.query(DiscoveryFinding).filter(DiscoveryFinding.campaign_id == camp.id,
                                                       DiscoveryFinding.kind == "cuello")
           if (f.metrics or {}).get("estructural")]
    assert cal, "la remesa semanal se reconoce como espera estructural"
    opps = (db.query(DiscoveryOpportunity).filter(DiscoveryOpportunity.campaign_id == camp.id)
            .order_by(DiscoveryOpportunity.score.desc()).all())
    assert opps[0].pattern == "triage_entrada"
    assert len({o.fingerprint for o in opps}) == len(opps)
    # métricas escritas en el proceso oficial
    from app.models.org import OrgProcess

    proc = db.query(OrgProcess).filter(OrgProcess.code == "FAC-PROV").first()
    assert any(s.medido for s in proc.steps)
    # Las colas por puesto no se muestran con menos de 5 actores
    assert all(not q["visible"] for q in fac["colas"] if q["actores"] < 5)


def test_xes_y_documento(db, demo):
    from app.services.discovery.documents import process_markdown

    camp, _ = demo
    xml = mining.export_xes(db, camp)
    assert xml.startswith("<?xml") and "<trace>" in xml and "@" not in xml
    gkey = next(k for k, a in camp.stats["analisis"].items() if a.get("codigo") == "FAC-PROV")
    path, md = process_markdown(db, camp, gkey)
    assert path == "procesos/fac-prov-real.md" and "Proceso real" in md


def _replay_ok(monkeypatch):
    class Msg:
        def __init__(self, c):
            self.message = SimpleNamespace(content=c)

    def fake(messages, **kw):
        text = messages[-1]["content"]
        dec = "devolver" if "Correo a externo" in text else "escalar" if "Aprobación por correo" in text else "tramitar"
        return SimpleNamespace(choices=[Msg(json.dumps({"decision": dec, "motivo": "ok"}))], usage=None)

    monkeypatch.setattr("app.services.llm.foundry_client.chat_completion", fake)


def test_propuesta_delegar_puertas_e_impacto(db, demo, admin, monkeypatch):
    camp, _ = demo
    opp = (db.query(DiscoveryOpportunity).filter(DiscoveryOpportunity.campaign_id == camp.id,
                                                 DiscoveryOpportunity.pattern == "triage_entrada").first())
    payload = proposals.draft_from_opportunity(db, opp)
    assert payload["intervencion"] == "delegar" and payload["catalogo"]["consultado"]
    bad = dict(payload, modo="nuevo", ampliacion=None, catalogo={"consultado": False},
               agente={"name": "Triage", "mission": "Registrar lo que llega"})
    with pytest.raises(proposals.ProposalError):
        proposals.parse_payload(bad)
    prop = proposals.create_proposal(db, payload, opportunity=opp, campaign=camp)
    assert prop.status == "propuesta" and opp.status == "propuesta"
    if prop.blocked_reason:  # sin los MCP de Spider registrados en este entorno de test
        pytest.skip(f"Tools no registradas: {prop.blocked_reason}")
    proposals.approve(db, prop, admin, "ok")
    agent = db.get(Agent, prop.draft_agent_id)
    assert agent is not None and agent.enabled is False
    assert agent.status == "prototipo" or payload["modo"] == "ampliar"
    from app.models.org import OrgProcessStep

    step = db.query(OrgProcessStep).filter(OrgProcessStep.process_id == prop.process_id,
                                           OrgProcessStep.key == "registro").first()
    assert step.dara == "delegar" and step.agent_id == agent.id and step.target_level == 3
    proposals.advance(db, prop, admin)                       # → replay
    with pytest.raises(proposals.ProposalError):
        proposals.advance(db, prop, admin)                   # sin replay apto no hay sombra
    _replay_ok(monkeypatch)
    from app.services.discovery.evaluation import replay

    ev = replay(db, prop, 10)
    assert ev.verdict == "apto", ev.note
    proposals.advance(db, prop, admin)                       # → sombra
    assert prop.status == "sombra" and agent.enabled and step.current_level == 2
    with pytest.raises(proposals.ProposalError):
        proposals.advance(db, prop, admin)                   # sin revisiones en sombra
    with pytest.raises(proposals.ProposalError):
        proposals.advance(db, prop, admin, force=True)       # forzar exige nota
    proposals.advance(db, prop, admin, force=True, note="Piloto acotado aprobado por dirección")
    assert prop.status == "hitl" and step.current_level == 3 and agent.status in ("publicado", "prototipo")
    assert "[forzado]" in (prop.history[-1]["nota"] or "")
    from app.services.discovery.evaluation import impact

    res = impact(db, prop)
    assert res["disponible"] and res["despues"]["registro_oficial_p50_h"] < res["antes"]["registro_oficial_p50_h"]
    db.commit()


def test_propuesta_redisenar_y_descarte(db, demo, admin):
    camp, _ = demo
    opp = (db.query(DiscoveryOpportunity).filter(DiscoveryOpportunity.campaign_id == camp.id,
                                                 DiscoveryOpportunity.pattern == "aprobacion_en_sistema").first())
    prop = proposals.create_proposal(db, proposals.draft_from_opportunity(db, opp), opportunity=opp, campaign=camp)
    assert proposals.flow_for(prop)[2] == "implantada"
    with pytest.raises(proposals.ProposalError):
        proposals.create_proposal(db, proposals.draft_from_opportunity(db, opp), opportunity=opp, campaign=camp)
    proposals.approve(db, prop, admin)
    from app.models.org import OrgProcess

    assert db.get(OrgProcess, prop.process_id).status == "en_rediseno"
    proposals.advance(db, prop, admin)
    assert prop.status == "implantada" and prop.deployed_at is not None
    other = (db.query(DiscoveryOpportunity).filter(DiscoveryOpportunity.campaign_id == camp.id,
                                                   DiscoveryOpportunity.pattern == "registro_paralelo").first())
    p2 = proposals.create_proposal(db, proposals.draft_from_opportunity(db, other), opportunity=other, campaign=camp)
    with pytest.raises(proposals.ProposalError):
        proposals.discard(db, p2, admin, "")
    proposals.discard(db, p2, admin, "La hoja la usa también Tesorería")
    assert p2.status == "descartada" and other.status == "descartada"
    db.commit()


def test_herramientas_por_rol(db, demo, admin):
    from app.services.discovery import tools
    from app.services.discovery.unit import install, installed_agents

    camp, _ = demo
    install(db, admin.id, enabled=False)
    agents = installed_agents(db)
    analyst, architect = agents["analista"], agents["arquitecto"]
    names = {t["function"]["name"] for t in tools.tool_schemas(architect)}
    assert "catalogo_buscar" in names and "discovery_nombrar_actividad" not in names
    r = json.loads(tools.execute(db, "transformacion_proponer", {"oportunidad": "x", "payload": {}},
                                 agent=analyst, user=admin, session_id=None))
    assert r["ok"] is False and "no está disponible" in r["error"]
    r = json.loads(tools.execute(db, "discovery_procesos", {"campana": camp.id}, agent=analyst, user=admin,
                                 session_id=None))
    assert r["ok"] and any(p["codigo"] == "FAC-PROV" for p in r["procesos"])
    r = json.loads(tools.execute(db, "catalogo_buscar", {"campana": camp.id, "consulta": "triage facturas jira"},
                                 agent=architect, user=admin, session_id=None))
    assert r["ok"]


def test_puerta_legal(db, admin):
    camp = DiscoveryCampaign(name="Sin base legal", owner_user_id=admin.id)
    db.add(camp)
    db.flush()
    with pytest.raises(pipeline.CampaignError) as exc:
        pipeline.start(db, camp)
    assert "EIPD" in str(exc.value)
    db.rollback()


def test_rls_aislamiento_entre_empresas(db, demo):
    """Otra empresa no ve los artefactos de la campaña (ORM + RLS)."""
    from app.core.tenancy import system_scope, tenant_scope
    from app.models.tenant import Tenant

    camp, _ = demo
    camp_id = camp.id
    with system_scope():
        other = Tenant(slug=f"spider-{uuid.uuid4().hex[:6]}", name="Otra", status="active")
        db.add(other)
        db.commit()
        oid = other.id
    try:
        with tenant_scope(oid):
            s = SessionLocal()
            try:
                assert s.query(DiscoveryArtifact).count() == 0
                assert s.get(DiscoveryCampaign, camp_id) is None
            finally:
                s.close()
    finally:
        with system_scope():
            db.delete(db.get(Tenant, oid))
            db.commit()
