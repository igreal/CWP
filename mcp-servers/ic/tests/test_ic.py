"""Tests de los MCP de Argos (sin red: transporte HTTP simulado)."""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest
import yaml

CTX_A = {"tenant": "empresa-a", "tenant_id": 1}
CTX_B = {"tenant": "empresa-b", "tenant_id": 2}


@pytest.fixture(autouse=True)
def entorno(tmp_path, monkeypatch):
    monkeypatch.setenv("IC_DATA_ROOT", str(tmp_path))
    monkeypatch.setenv("IC_HOST_MIN_INTERVAL_S", "0")
    from icshared import http
    http.set_client(None)
    yield tmp_path
    http.set_client(None)


def mock(rutas: dict):
    """rutas: {fragmento_url: (status, cuerpo, content_type)}; robots.txt → 404 salvo que se indique."""
    def handler(req: httpx.Request):
        u = str(req.url)
        for frag, (st, body, ct) in rutas.items():
            if frag in u:
                content = body if isinstance(body, (bytes, str)) else json.dumps(body)
                return httpx.Response(st, content=content, headers={"content-type": ct})
        return httpx.Response(404, content=b"")
    from icshared import http
    c = http.PoliteClient(transport=httpx.MockTransport(handler))
    http.set_client(c)
    return c


def escribir(tmp, tenant, nombre, data):
    d = Path(tmp) / "tenants" / tenant
    d.mkdir(parents=True, exist_ok=True)
    (d / nombre).write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


# --- grafo -------------------------------------------------------------------------

def test_grafo_aislado_por_empresa():
    from icshared.store import Grafo
    Grafo(CTX_A).entidad_alta("empresa", "Rival")
    assert Grafo(CTX_A).entidad_buscar("rival")
    assert not Grafo(CTX_B).entidad_buscar("rival")


def test_ach_y_track_record():
    from icshared.store import Grafo, expresion
    g = Grafo(CTX_A)
    e = g.entidad_alta("empresa", "Rival")["id"]
    ev = [g.evento_registrar("talento", "contratacion_masiva", f"señal {i}", "test", entidad_id=e)["id"] for i in range(3)]
    h = g.hipotesis_registrar("¿Lanza producto en Portugal?", [
        {"id": "H1", "texto": "Expansión a Portugal", "a_favor": ev[:2], "en_contra": []},
        {"id": "H2", "texto": "Refuerzo en España", "a_favor": [ev[2]], "en_contra": ev[:2]},
    ])
    assert h["conclusion"] == "Expansión a Portugal"
    with pytest.raises(ValueError):
        g.hipotesis_registrar("x", [{"texto": "solo una"}])
    p1 = g.prediccion_registrar("Rival abre en Lisboa antes de marzo", "Anuncio oficial o registro mercantil en Portugal",
                                0.7, str(date.today() + timedelta(days=90)), e)
    p2 = g.prediccion_registrar("Rival sube precios", "Cambio de tarifa publicado en su web de tarifas",
                                0.2, str(date.today() + timedelta(days=30)), e)
    assert p1["expresion"] == "probable" and expresion(0.97) == "casi seguro"
    with pytest.raises(ValueError):
        g.prediccion_resolver(p1["id"], True, None, "DW-14")
    g.prediccion_resolver(p1["id"], True, ev[0], "DW-14")
    g.prediccion_resolver(p2["id"], False, ev[1], "DW-14")
    tr = g.track_record()
    assert tr["resueltas"] == 2 and tr["brier"] == round(((0.7 - 1) ** 2 + 0.2 ** 2) / 2, 4)


def test_evento_deduplicado_y_relevancia():
    from icshared.store import Grafo
    g = Grafo(CTX_A)
    e = g.entidad_alta("empresa", "Rival", "competidor_directo")["id"]
    a = g.evento_registrar("corporativo", "fusion_adquisicion", "Rival absorbe a X", "BORME", entidad_id=e, url="u1")
    b = g.evento_registrar("corporativo", "fusion_adquisicion", "Rival absorbe a X", "BORME", entidad_id=e, url="u1")
    assert not a["duplicado"] and b["duplicado"] and a["relevancia"] == 1.0


# --- difusión (salida principal) ---------------------------------------------------------

def _preparar_tenant(tmp):
    escribir(tmp, "empresa-a", "listas.yaml", {"listas": {
        "direccion": {"nombre": "Dirección", "tipos": ["semanal", "flash"],
                      "destinatarios": [{"email": "ceo@cliente.es", "nombre": "CEO"},
                                        {"email": "cfo@cliente.es", "nombre": "CFO"},
                                        {"email": "CEO@cliente.es"}, {"email": "no-es-email"}],
                      "revisores": [{"email": "ic@cliente.es"}]}}})
    escribir(tmp, "empresa-a", "difusion.yaml", {"transporte": "archivo", "remitente": {"email": "ic@cliente.es"},
                                                "baja_mailto": "ic@cliente.es"})


def _boletin(ev, extra=""):
    hoy = date.today()
    return {"titulo": "Semana 42: Rival prepara Portugal", "desde": str(hoy - timedelta(days=7)), "hasta": str(hoy),
            "resumen": ["Rival acelera la contratación comercial en Lisboa."],
            "secciones": [{"titulo": "Movimientos", "items": [{
                "titular": "Rival contrata 8 comerciales en Lisboa", "probabilidad": 0.7, "prioridad": "alta",
                "lectura": "Ocho ofertas comerciales nuevas en Lisboa en 30 días apuntan a una apertura." + extra,
                "implicacion": "Nuestras cuentas portuguesas quedan expuestas.", "accion": "Blindar las renovaciones de Q1.",
                "evidencias": ev}]}],
            "predicciones": [], "firma": "Director de inteligencia"}


def test_boletin_flujo_completo(entorno):
    from icservers import ic_difusion as d
    from icshared.store import Grafo
    _preparar_tenant(entorno)
    g = Grafo(CTX_A)
    e = g.entidad_alta("empresa", "Rival")["id"]
    ev = g.evento_registrar("talento", "contratacion_masiva", "Rival: 8 ofertas en Lisboa", "ATS greenhouse",
                            entidad_id=e, url="https://boards.greenhouse.io/rival/1")["id"]
    listas = d.listas_obtener(cwp_ctx=CTX_A)["listas"]
    assert listas["direccion"]["destinatarios"] == 2  # duplicado e inválido descartados
    assert "ceo@cliente.es" not in json.dumps(listas)
    r = d.boletin_preparar("semanal", "direccion", _boletin([ev]), cwp_ctx=CTX_A)
    assert r["ok"], r
    bid = r["boletin_id"]
    assert d.boletin_enviar(bid, cwp_ctx=CTX_A)["ok"] is False  # sin verificar
    v = d.boletin_verificar(bid, cwp_ctx=CTX_A)
    assert v["estado"] == "verificado", v
    assert d.boletin_enviar_prueba(bid, cwp_ctx=CTX_A)["enviados"] == 1
    d.suscripcion_baja("cfo@cliente.es", "direccion", cwp_ctx=CTX_A)
    s = d.boletin_enviar(bid, cwp_ctx=CTX_A)
    assert s["ok"] and s["enviados"] == 1
    assert d.boletin_enviar(bid, cwp_ctx=CTX_A)["omitidos"] == 1  # idempotente
    emls = sorted((Path(entorno) / "tenants/empresa-a/salida").glob("*.eml"))
    assert len(emls) == 2
    raw = emls[-1].read_text(errors="ignore")
    assert "List-Unsubscribe" in raw and "Rival contrata 8 comerciales" in raw
    html = d.boletin_obtener(bid, "html", cwp_ctx=CTX_A)["contenido"]
    assert "probable · 70 %" in html and "greenhouse.io/rival/1" in html
    # otra empresa no ve el boletín
    assert d.boletin_obtener(bid, cwp_ctx=CTX_B)["ok"] is False


@pytest.mark.parametrize("extra,error", [
    (" Contacto: juan.perez@rival.com.", "email"),
    (" Llamad al 612 345 678.", "teléfono"),
    (" Sin duda lo harán.", "certeza"),
    (" Recomendamos invertir ya.", "inversión"),
])
def test_verificacion_bloquea(entorno, extra, error):
    from icservers import ic_difusion as d
    from icshared.store import Grafo
    _preparar_tenant(entorno)
    g = Grafo(CTX_A)
    ev = g.evento_registrar("medios", "noticia", "Nota de prensa", "rival.es", url="https://rival.es/n")["id"]
    bid = d.boletin_preparar("semanal", "direccion", _boletin([ev], extra), cwp_ctx=CTX_A)["boletin_id"]
    v = d.boletin_verificar(bid, cwp_ctx=CTX_A)
    assert v["estado"] == "borrador" and any(error in x for x in v["errores"]), v


def test_importes_no_son_telefonos(entorno):
    from icservers import ic_difusion as d
    from icshared.store import Grafo
    _preparar_tenant(entorno)
    ev = Grafo(CTX_A).evento_registrar("publico", "adjudicacion", "Adjudicación", "PLACSP", url="https://x/1")["id"]
    bid = d.boletin_preparar("semanal", "direccion", _boletin([ev], " Importe de 900.000.000 € y 612 000 000 €."),
                             cwp_ctx=CTX_A)["boletin_id"]
    assert d.boletin_verificar(bid, cwp_ctx=CTX_A)["estado"] == "verificado"


def test_contrato_y_lista(entorno):
    from icservers import ic_difusion as d
    _preparar_tenant(entorno)
    assert d.boletin_preparar("semanal", "inexistente", {}, cwp_ctx=CTX_A)["ok"] is False
    assert d.boletin_preparar("deep_dive", "direccion", {}, cwp_ctx=CTX_A)["ok"] is False  # tipo no admitido
    r = d.boletin_preparar("semanal", "direccion", {"titulo": "x"}, cwp_ctx=CTX_A)
    assert r["ok"] is False and r["error"] == "contrato no válido"
    b = _boletin(["EV-99999"])
    bid = d.boletin_preparar("semanal", "direccion", b, cwp_ctx=CTX_A)["boletin_id"]
    assert any("no existe" in e for e in d.boletin_verificar(bid, cwp_ctx=CTX_A)["errores"])


# --- web ------------------------------------------------------------------------------------

HTML1 = """<html><body><nav>menú</nav><h1>Tarifas</h1><p>Tarifa Fija 0,129 €</p>
<script type="application/ld+json">{"@type":"Product","name":"Tarifa Fija","offers":{"price":"49.90"}}</script></body></html>"""
HTML2 = HTML1.replace("49.90", "54.90")


def test_precios_y_cambio():
    from icservers import ic_web
    from icshared.store import Grafo
    estado = {"html": HTML1}
    from icshared import http

    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /privado")
        return httpx.Response(200, text=estado["html"])
    http.set_client(http.PoliteClient(transport=httpx.MockTransport(handler)))
    g = Grafo(CTX_A)
    e = g.entidad_alta("empresa", "Rival")["id"]
    assert ic_web.precios(HTML1) == {"Tarifa Fija": 49.9}
    assert ic_web.web_vigilar("https://rival.es/tarifas", e, "precios", cwp_ctx=CTX_A)["estado"] == "linea_base"
    estado["html"] = HTML2
    r = ic_web.web_vigilar("https://rival.es/tarifas", e, "precios", cwp_ctx=CTX_A)
    ev = r["eventos"][0]
    assert ev["tipo"] == "cambio_precio" and ev["datos"]["cambios"][0]["delta_pct"] == 10.02
    assert ic_web.web_vigilar("https://rival.es/privado/x", cwp_ctx=CTX_A)["ok"] is False
    assert ic_web.fuente_verificar("https://www.linkedin.com/company/x", cwp_ctx=CTX_A)["permitido"] is False


def test_precios_texto_formato_es():
    from icservers.ic_web import precios
    p = precios("<html><body><p>Plan Pro 1.299,00 €</p><p>Plan Básico 19,90 €</p></body></html>")
    assert p == {"Plan Pro": 1299.0, "Plan Básico": 19.9}


# --- registros y público ------------------------------------------------------------------------

BORME_TXT = """SECCIÓN PRIMERA
123456 - RIVAL ENERGIA SA.
Nombramientos. Con.Delegado: GARCIA LOPEZ JUAN. Ampliación de capital. Capital: 1.500.000,00 Euros. Resultante Suscrito: 3.000.000,00 Euros. Datos registrales. T 1 , F 2.
123457 - NUEVA SOLAR SL.
Constitución. Comienzo de operaciones: 1.10.26. Objeto social: La comercialización de energía eléctrica y autoconsumo. Domicilio: C/ X (MADRID). Capital: 3.000,00 Euros.
"""


def test_borme_parse_sin_personas():
    from icservers.ic_registros import _norm, parse_borme_a
    e = parse_borme_a(BORME_TXT)
    assert [x["sociedad"] for x in e] == ["RIVAL ENERGIA SA", "NUEVA SOLAR SL"]
    assert set(e[0]["actos"]) >= {"Nombramientos", "Ampliación de capital"}
    assert "GARCIA" not in json.dumps(e) and e[0]["cargos"] == ["Con.Delegado"]
    assert "comercialización de energía" in e[1]["objeto"]
    assert _norm("Rival Energía, S.A.") != "" and _norm("RIVAL ENERGIA SA") == "RIVAL ENERGIA"


def test_sumario_items():
    from icservers.ic_registros import _items
    j = {"sumario": {"diario": [{"seccion": [
        {"codigo": "A", "nombre": "Sección primera", "item": [{"identificador": "BORME-A-1", "titulo": "MADRID",
                                                               "url_pdf": {"texto": "https://www.boe.es/a.pdf"}}]}]}]}}
    it = list(_items(j))
    assert it[0]["seccion"] == "A" and it[0]["pdf"] == "https://www.boe.es/a.pdf"


PLACSP_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:cac="urn:cac" xmlns:cbc="urn:cbc" xmlns:p="urn:place">
<link rel="next" href="https://contrataciondelsectorpublico.gob.es/next.atom"/>
<entry><id>https://x/1</id><title>Suministro de energia electrica</title><updated>2026-10-19T10:00:00Z</updated>
<link href="https://contrataciondelsectorpublico.gob.es/1"/>
<p:ContractFolderStatus><cbc:ContractFolderID>EXP-1</cbc:ContractFolderID><p:ContractFolderStatusCode>ADJ</p:ContractFolderStatusCode>
<p:LocatedContractingParty><cac:Party><cac:PartyName><cbc:Name>Ayuntamiento X</cbc:Name></cac:PartyName></cac:Party></p:LocatedContractingParty>
<cac:ProcurementProject><cac:RequiredCommodityClassification><cbc:ItemClassificationCode>09310000</cbc:ItemClassificationCode></cac:RequiredCommodityClassification>
<cac:BudgetAmount><cbc:TotalAmount>120000</cbc:TotalAmount></cac:BudgetAmount></cac:ProcurementProject>
<cac:TenderResult><cac:WinningParty><cac:PartyIdentification><cbc:ID>A00000000</cbc:ID></cac:PartyIdentification>
<cac:PartyName><cbc:Name>RIVAL ENERGIA SA</cbc:Name></cac:PartyName></cac:WinningParty></cac:TenderResult>
</p:ContractFolderStatus></entry></feed>"""


def test_placsp_parse_y_barrido(entorno):
    from icservers import ic_publico
    from icshared.store import Grafo
    e, sig = ic_publico.parse_placsp(PLACSP_XML)
    assert sig.endswith("next.atom") and e[0]["organo"] == "Ayuntamiento X"
    assert e[0]["adjudicatarios"] == [{"nombre": "RIVAL ENERGIA SA", "nif": "A00000000"}] and e[0]["cpv"] == ["09310000"]
    escribir(entorno, "empresa-a", "vigilancia.yaml", {"sector": {"cpv": ["0931"]},
             "competidores": [{"nombre": "Rival Energía", "ids": {"cif": "A-00000000"}}]})
    mock({"sindicacion_643": (200, PLACSP_XML, "application/atom+xml")})
    r = ic_publico.publico_barrido(1, cwp_ctx=CTX_A)
    tipos = {x["tipo"] for x in r["nuevos"]}
    assert "adjudicacion" in tipos, r
    assert Grafo(CTX_A).eventos(capa="publico")[0]["fuente"] == "PLACSP"


# --- talento y voz ---------------------------------------------------------------------------------

def test_talento_contratacion_masiva(entorno):
    from icservers import ic_talento
    escribir(entorno, "empresa-a", "vigilancia.yaml", {"umbrales": {"contratacion_masiva": 3},
             "competidores": [{"nombre": "Rival", "ats": {"proveedor": "greenhouse", "cuenta": "rival"}}]})
    jobs = {"jobs": [{"id": 1, "title": "Office Manager", "location": {"name": "Madrid"}}]}
    mock({"boards-api.greenhouse.io": (200, jobs, "application/json")})
    assert ic_talento.talento_barrido(cwp_ctx=CTX_A)["eventos_nuevos"] == 0  # línea base
    jobs["jobs"] += [{"id": i, "title": f"Account Executive {i}", "location": {"name": "Lisboa"},
                      "absolute_url": f"https://g/{i}"} for i in range(2, 6)]
    mock({"boards-api.greenhouse.io": (200, jobs, "application/json")})
    r = ic_talento.talento_barrido(cwp_ctx=CTX_A)
    assert r["eventos_nuevos"] == 1 and "ventas" in r["nuevos"][0]["titulo"], r
    assert ic_talento.funcion("Senior Data Scientist") == "ia_datos"


def test_voz_agregado_y_anonimizado():
    from icservers.ic_voz import agregado, anonimizar
    a = agregado([{"nota": 1, "texto": "Muy caro y subida de precio"}, {"nota": 5, "texto": "bien"},
                  {"nota": 2, "texto": "La app se cuelga"}])
    assert a["pct_negativas"] == 0.667 and a["temas_negativos"]["precio"] == 1
    assert "[email]" in anonimizar("escribidme a a@b.com") and "[número]" in anonimizar("llama al 600 000 000")
