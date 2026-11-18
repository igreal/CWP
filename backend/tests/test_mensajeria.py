"""CWP 3.2 · Mensajería entre agentes (bus supervisado) y bandeja de avisos."""
from __future__ import annotations

import json
import uuid
from types import SimpleNamespace

import pytest

from app.core.database import SessionLocal
from app.models.agent import Agent
from app.models.agent_bus import AgentNotice, BusChannel, BusMessage
from app.services import agent_bus as BUS
from app.services import bus_tools as BT
from app.services import notices as N


@pytest.fixture()
def db():
    s = SessionLocal()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


def _user(db, tag):
    from tests.test_agents_crud import _make_user

    return _make_user(db, f"{tag}-{uuid.uuid4().hex[:6]}@example.com")


@pytest.fixture()
def world(db, monkeypatch):
    """Tres agentes con responsable: A (compras), B (contabilidad), C (tesorería)."""
    tag = uuid.uuid4().hex[:5]
    boss, owner_b = _user(db, "jefa"), _user(db, "conta")
    a = Agent(slug=f"compras-{tag}", name=f"DW-A{tag} Compras", enabled=True, owner_user_id=boss.id)
    b = Agent(slug=f"conta-{tag}", name=f"DW-B{tag} Contabilidad", enabled=True, owner_user_id=owner_b.id)
    c = Agent(slug=f"teso-{tag}", name=f"DW-C{tag} Tesorería", enabled=True, owner_user_id=boss.id)
    db.add_all([a, b, c])
    db.commit()
    # Entrega síncrona: el despachador ejecuta en el mismo hilo del test.
    monkeypatch.setattr(BUS, "_submit", lambda tid, mid: BUS._execute(tid, mid) or True)
    monkeypatch.setattr(BUS, "signal", lambda tid, mid: False)
    yield SimpleNamespace(a=a, b=b, c=c, boss=boss, owner_b=owner_b, tag=tag)
    db.rollback()
    slugs = [a.slug, b.slug, c.slug]
    for m in db.query(BusMessage).all():
        if m.sender_ref in slugs or m.recipient in slugs or any(d.get("agente") in slugs for d in m.deliveries or []):
            db.delete(m)
    for ch in db.query(BusChannel).filter(BusChannel.slug.like(f"%{tag}%")).all():
        db.delete(ch)
    for n in db.query(AgentNotice).filter(AgentNotice.agent_id.in_([a.id, b.id, c.id])).all():
        db.delete(n)
    db.commit()
    from app.services.agent_catalog_service import delete_agent

    for ag in (a, b, c):
        delete_agent(db, db.merge(ag))


def _fake_agents(monkeypatch, behaviour):
    """Sustituye el turno del LLM: behaviour(db, agent_slug, prompt, session) -> texto final."""
    calls = []

    def fake_send(db_, session, user, text, files=None):
        agent = db_.get(Agent, session.agent_id)
        calls.append((agent.slug, text))
        out = behaviour(db_, agent, text, session, user) or ""
        return None, SimpleNamespace(content_html=f"<p>{out}</p>"), None

    monkeypatch.setattr("app.services.inbox_service.send_message", fake_send)
    return calls


def _linked(db, ref, kind=None):
    rows = [n for n in db.query(AgentNotice).all() if str((n.link or {}).get("id")) == str(ref)]
    return [n for n in rows if kind is None or n.kind == kind]


def _tool(db, name, args, agent, session=None, user=None):
    return json.loads(BT.execute_bus_tool(db, name, args, agent=agent, user=user,
                                          session_id=str(session.id) if session is not None else None))


def test_pregunta_y_respuesta_entre_agentes(db, world, monkeypatch):
    w = world

    def behaviour(db_, agent, text, session, user):
        if agent.slug == w.b.slug:
            # B contesta explícitamente con la herramienta
            code = text.split("[Mensaje ")[1].split(" ")[0]
            r = _tool(db_, BT.T_ENVIAR, {"mensaje": "La factura F-12 está contabilizada", "en_respuesta_a": code},
                      agent, session)
            assert r["ok"], r
            return "Contestado"
        return "Gracias, sigo con el pago"

    calls = _fake_agents(monkeypatch, behaviour)
    r = _tool(db, BT.T_ENVIAR, {"destino": w.b.slug, "tipo": "pregunta", "asunto": "F-12",
                                "mensaje": "¿Está contabilizada la factura F-12?"}, w.a)
    assert r["ok"] and r["mensaje"].startswith("MSG-"), r
    q = BUS.find_message(db, r["mensaje"])
    db.refresh(q)
    assert q.status == "entregado" and q.deliveries[0]["estado"] == "procesado"
    replies = db.query(BusMessage).filter(BusMessage.reply_to_id == q.id).all()
    assert len(replies) == 1
    rep = replies[0]
    db.refresh(rep)
    assert rep.recipient == w.a.slug and rep.thread_id == q.thread_id and rep.hops == 1
    assert rep.status == "entregado", (rep.deliveries, rep.history)
    # A recibió la respuesta en su turno; B y A tienen una conversación por hilo
    assert [c[0] for c in calls] == [w.b.slug, w.a.slug]
    assert "La factura F-12 está contabilizada" in calls[1][1]
    assert len(BUS.thread_sessions(db, q.thread_id)) == 2


def test_pregunta_sin_respuesta_explicita_se_contesta_con_el_texto(db, world, monkeypatch):
    w = world
    _fake_agents(monkeypatch, lambda db_, a, t, s, u: "Saldo disponible: 12.000 €" if a.slug == w.c.slug else "ok")
    msg = BUS.publish(db, sender_kind="agente", sender_ref=w.a.slug, sender_label=w.a.name, recipient=w.c.slug,
                      kind="pregunta", body="¿Saldo disponible?")
    BUS.kick(db, msg)
    rep = db.query(BusMessage).filter(BusMessage.reply_to_id == msg.id).one()
    assert rep.kind == "respuesta" and "12.000" in rep.body and rep.sender_ref == w.c.slug


def test_canal_difunde_a_suscriptores_y_pausa(db, world, monkeypatch):
    w = world
    calls = _fake_agents(monkeypatch, lambda *a: "Visto")
    ch = BUS.create_channel(db, w.boss, name=f"Pagos {w.tag}", subscribers=[w.b.slug, w.c.slug, w.a.slug])
    db.commit()
    BUS.update_channel(db, ch, w.boss, paused=True)
    db.commit()
    r = _tool(db, BT.T_ENVIAR, {"canal": ch.slug, "tipo": "evento", "mensaje": "Remesa del martes generada"}, w.a)
    m = BUS.find_message(db, r["mensaje"])
    db.refresh(m)
    # El remitente no se escucha a sí mismo; con el canal pausado no se entrega
    assert {d["agente"] for d in m.deliveries} == {w.b.slug, w.c.slug}
    assert m.status == "en_cola" and calls == []
    BUS.update_channel(db, ch, w.boss, paused=False)
    BUS.kick(db)
    db.refresh(m)
    assert m.status == "entregado" and sorted(c[0] for c in calls) == sorted([w.b.slug, w.c.slug])


def test_canal_con_aprobacion_y_supervision(db, world, monkeypatch):
    w = world
    calls = _fake_agents(monkeypatch, lambda *a: "Hecho")
    ch = BUS.create_channel(db, w.boss, name=f"Bancos {w.tag}", subscribers=[w.c.slug], requires_approval=True)
    db.commit()
    m = BUS.publish(db, sender_kind="agente", sender_ref=w.a.slug, sender_label=w.a.name, channel=ch.slug,
                    body="Transfiere 500 € al proveedor X")
    BUS.kick(db, m)
    assert m.status == "pendiente_aprobacion" and calls == []
    accion = db.query(AgentNotice).filter(AgentNotice.kind == "accion", AgentNotice.agent_id == w.a.id).one()
    assert accion.link["tipo"] == "mensaje" and str(accion.user_id) == str(w.boss.id)

    # Una persona retiene, edita, libera: el agente recibe el texto editado
    BUS.hold(db, m, w.boss, "Revisar importe")
    BUS.edit(db, m, w.boss, body="Transfiere 450 € al proveedor X")
    with pytest.raises(BUS.BusError):
        BUS.approve(db, m, w.boss)  # retenido: no se aprueba, se libera
    BUS.release(db, m, w.boss)
    BUS.kick(db, m)
    db.refresh(m)
    assert m.status == "entregado" and "450 €" in calls[0][1]
    acciones = [h["accion"] for h in m.history]
    assert acciones[:2] == ["publicado", "pendiente de aprobación"]
    assert {"retenido", "editado", "liberado", "entregado"} <= set(acciones)
    db.refresh(accion)
    assert accion.resolved_at is not None
    with pytest.raises(BUS.BusError):
        BUS.cancel(db, m, w.boss)


def test_guardarrailes(db, world, monkeypatch):
    w = world
    _fake_agents(monkeypatch, lambda *a: "")
    r = _tool(db, BT.T_ENVIAR, {"destino": w.a.slug, "mensaje": "hola"}, w.a)
    assert not r["ok"] and "sí mismo" in r["error"]
    r = _tool(db, BT.T_ENVIAR, {"destino": "no-existe", "mensaje": "hola"}, w.a)
    assert not r["ok"]
    # Bucle: una cadena de respuestas que supera la profundidad queda retenida y avisa
    prev = BUS.publish(db, sender_kind="agente", sender_ref=w.a.slug, sender_label=w.a.name, recipient=w.b.slug,
                       body="ping")
    prev.status = "entregado"
    for i in range(BUS.MAX_HOPS):
        sender, other = (w.b, w.a) if i % 2 == 0 else (w.a, w.b)
        prev = BUS.publish(db, sender_kind="agente", sender_ref=sender.slug, sender_label=sender.name,
                           reply_to=prev, body=f"pong {i}")
        assert prev.status == "en_cola"
        prev.status = "entregado"
    last = w.b if BUS.MAX_HOPS % 2 == 0 else w.a
    loop = BUS.publish(db, sender_kind="agente", sender_ref=last.slug, sender_label=last.name, reply_to=prev,
                       body="otra vez")
    assert loop.status == "retenido" and "bucle" in loop.held_reason
    db.commit()
    assert len(_linked(db, loop.id, "problema")) >= 1
    # Ritmo por agente
    monkeypatch.setattr(BUS, "MAX_PER_AGENT_PER_MINUTE", 2)
    held = BUS.publish(db, sender_kind="agente", sender_ref=w.c.slug, sender_label=w.c.name, recipient=w.b.slug,
                       body="1")
    held = BUS.publish(db, sender_kind="agente", sender_ref=w.c.slug, sender_label=w.c.name, recipient=w.b.slug,
                       body="2")
    held = BUS.publish(db, sender_kind="agente", sender_ref=w.c.slug, sender_label=w.c.name, recipient=w.b.slug,
                       body="3")
    assert held.status == "retenido" and "en un minuto" in held.held_reason


def test_fallo_de_entrega_reintenta_y_avisa(db, world, monkeypatch):
    w = world

    def boom(*a):
        raise RuntimeError("Modelo de IA no disponible")

    _fake_agents(monkeypatch, boom)
    m = BUS.publish(db, sender_kind="agente", sender_ref=w.a.slug, sender_label=w.a.name, recipient=w.b.slug,
                    body="Concilia el banco")
    BUS.kick(db, m)
    db.refresh(m)
    assert m.status == "en_cola" and m.deliveries[0]["estado"] == "error"  # 1.er intento: se reintenta
    BUS.dispatch_pending(db)
    db.refresh(m)
    assert m.status == "error" and m.deliveries[0]["intentos"] == 2
    fallo = db.query(AgentNotice).filter(AgentNotice.kind == "fallo", AgentNotice.agent_id == w.b.id).one()
    assert str(fallo.user_id) == str(w.owner_b.id)
    _fake_agents(monkeypatch, lambda *a: "Conciliado")
    BUS.retry(db, m, w.boss)
    BUS.kick(db, m)
    db.refresh(m)
    assert m.status == "entregado"


def test_notificar_usuario_y_responder(db, world, monkeypatch):
    w = world
    seen = []

    def behaviour(db_, agent, text, session, user):
        seen.append(text)
        return "Entendido: uso la cuenta 572"

    _fake_agents(monkeypatch, behaviour)
    r = _tool(db, BT.T_NOTIFICAR, {"tipo": "duda", "titulo": "¿Qué cuenta uso para el banco nuevo?",
                                   "mensaje": "No está en el plan contable"}, w.b)
    assert r["ok"] and r["avisados"] == 1
    n = db.query(AgentNotice).filter(AgentNotice.agent_id == w.b.id, AgentNotice.kind == "duda").one()
    assert str(n.user_id) == str(w.owner_b.id) and n.requires_reply
    owner = db.merge(w.owner_b)
    assert N.counts_for_user(db, owner)["accion"] >= 1
    assert n.id in [x.id for x in N.list_for_user(db, owner, "dudas")]
    assert N.can_see(db, n, w.boss) is False

    msg = N.reply(db, n, owner, "Usa la 572")
    BUS.kick(db, msg)
    db.refresh(n)
    assert n.resolved_at is not None and n.reply == "Usa la 572"
    assert "Usa la 572" in seen[0] and msg.sender_kind == "persona" and msg.recipient == w.b.slug
    # La contestación del agente llega a la bandeja de quien respondió
    back = db.query(AgentNotice).filter(AgentNotice.kind == "respuesta", AgentNotice.user_id == owner.id).one()
    assert "572" in back.body


def test_avisos_de_ciclo(db, world):
    from app.models.agent_run import AgentRun
    from app.services import agent_run_engine as ENG

    w = world
    run = AgentRun(agent_id=w.a.id, correlation_id=f"krl-{w.tag}", status="running", created_by=w.boss.id)
    db.add(run)
    db.flush()
    ENG._create_run_inbox_item(db, run, w.a, item_type="approval", title="Aprobar perímetro",
                               description="12 activos", routing=["jefa"])
    (n,) = _linked(db, run.id)
    assert n.kind == "accion" and n.routing == ["jefa"] and n.source == "sistema"
    ENG.resolve_run_inbox_items(db, run)
    assert n.resolved_at is not None
    ENG.create_escalation_inbox_item(db, run, w.a, "Timeout del MCP", title_prefix="Fallo")
    assert len(_linked(db, run.id, "fallo")) == 1
    from app.models.inbox_item import InboxItem

    db.query(InboxItem).filter(InboxItem.run_id == run.id).delete()
    db.delete(run)
    db.commit()


def test_panel_de_agentes(db, world, monkeypatch):
    from app.models.agent_run import AgentRun
    from app.services.agent_panel import build_panel

    w = world
    monkeypatch.setattr("app.services.inbox_helpers.agent_accessible_by_user", lambda a, u, d: True)
    run = AgentRun(agent_id=w.a.id, correlation_id=f"krl-p-{w.tag}", status="waiting_approval", created_by=w.boss.id)
    run2 = AgentRun(agent_id=w.c.id, correlation_id=f"krl-q-{w.tag}", status="running", created_by=w.boss.id)
    db.add_all([run, run2])
    db.commit()
    p = build_panel(db, db.merge(w.boss))
    by = {x["slug"]: x for x in p["agentes"]}
    assert by[w.a.slug]["estado"] == "esperando_persona"
    assert by[w.c.slug]["estado"] == "trabajando"
    assert by[w.b.slug]["estado"] == "disponible"
    assert any(j["id"] == str(run.id) and j["espera_persona"] for j in p["trabajos"])
    assert p["trabajos"][0]["espera_persona"]
    for r in (run, run2):
        db.delete(r)
    db.commit()
