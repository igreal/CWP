"""Demostración: siembra una empresa ficticia, genera un boletín semanal, lo verifica y lo
«envía» en modo archivo (.eml). Uso: IC_DATA_ROOT=/tmp/ic python deploy/demo_boletin.py [salida.html]
Todas las empresas y URLs son ficticias.
"""
import sys
from datetime import date, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "mcp-servers/ic"))
import yaml  # noqa: E402
from icservers import ic_difusion as D  # noqa: E402
from icshared.ctx import tenant_dir  # noqa: E402
from icshared.store import Grafo  # noqa: E402

CTX = {"tenant": "demo", "tenant_id": 99}
d = tenant_dir(CTX)
(d / "listas.yaml").write_text(yaml.safe_dump({"listas": {"direccion": {
    "nombre": "Comité de dirección", "tipos": ["semanal", "flash"],
    "destinatarios": [{"email": "direccion@cliente.example", "nombre": "Dirección general"},
                      {"email": "estrategia@cliente.example", "nombre": "Estrategia"}],
    "revisores": [{"email": "inteligencia@cliente.example"}]}}}, allow_unicode=True))
(d / "difusion.yaml").write_text(yaml.safe_dump({"transporte": "archivo", "baja_mailto": "inteligencia@cliente.example",
    "remitente": {"nombre": "Argos · Inteligencia", "email": "inteligencia@cliente.example"},
    "marca": {"nombre": "Argos · Inteligencia", "color": "#1f3a5f"}}, allow_unicode=True))

g = Grafo(CTX)
hoy = date.today()
dia = lambda n: f"{hoy - timedelta(days=n)}T09:00:00+00:00"
voltia = g.entidad_alta("empresa", "Voltia Energía", ids={"dominios": ["voltia.example"]})["id"]
lumen = g.entidad_alta("empresa", "Lumen Hogar", ids={"dominios": ["lumen.example"]})["id"]
nova = g.entidad_alta("empresa", "Nova Watt", "entrante")["id"]
ev = lambda **k: g.evento_registrar(**k)["id"]
e1 = ev(capa="talento", tipo="contratacion_masiva", titulo="Voltia Energía: 9 ofertas nuevas de ventas en 30 días (7 en Lisboa)",
        fuente="ATS greenhouse", entidad_id=voltia, url="https://boards.greenhouse.example/voltia", ts=dia(3))
e2 = ev(capa="web", tipo="url_nueva", titulo="42 URLs nuevas en voltia.example (/pt/)", fuente="voltia.example",
        entidad_id=voltia, url="https://voltia.example/pt/", ts=dia(4))
e3 = ev(capa="corporativo", tipo="ampliacion_capital", titulo="Voltia Energía: Ampliación de capital (capital 12.000.000,00 €)",
        fuente="BORME-A-2026-201-28", entidad_id=voltia, url="https://www.boe.es/borme/dias/2026/10/15/pdfs/BORME-A-2026-201-28.pdf", ts=dia(5))
e4 = ev(capa="web", tipo="cambio_precio", titulo="Lumen Hogar: 4 cambios de precio (4 subidas) en /tarifas", fuente="lumen.example",
        entidad_id=lumen, url="https://lumen.example/tarifas", ts=dia(2), datos={"delta_medio_pct": 6.1})
e5 = ev(capa="publicidad", tipo="campana_ads", titulo="Lumen Hogar: 14 anuncios nuevos centrados en «tarifa estable»",
        fuente="Meta Ad Library", entidad_id=lumen, url="https://www.facebook.com/ads/library/?id=000000", ts=dia(2))
e6 = ev(capa="voz", tipo="resena_patron", titulo="Lumen Hogar: negativas del 18 % al 31 % (tema: precio)", fuente="App Store",
        entidad_id=lumen, url="https://apps.apple.com/es/app/id000000000", ts=dia(1))
e7 = ev(capa="corporativo", tipo="producto_nuevo", titulo="Posible entrante: Nova Watt (MADRID)", fuente="BORME-A-2026-203-28",
        entidad_id=nova, url="https://www.boe.es/borme/dias/2026/10/17/pdfs/BORME-A-2026-203-28.pdf", ts=dia(3))
e8 = ev(capa="publico", tipo="adjudicacion", titulo="Voltia Energía gana «Suministro eléctrico de edificios municipales» (1,4 M€)",
        fuente="PLACSP", entidad_id=voltia, url="https://contrataciondelsectorpublico.gob.es/ejemplo", ts=dia(6))

g.hipotesis_registrar("¿Qué prepara Voltia Energía?", [
    {"id": "H1", "texto": "Entrada en Portugal", "a_favor": [e1, e2, e3], "en_contra": []},
    {"id": "H2", "texto": "Refuerzo comercial en España", "a_favor": [e3], "en_contra": [e1, e2]},
    {"id": "H3", "texto": "Ruido / rotación normal", "a_favor": [], "en_contra": [e1, e2, e3]}])
p_new = g.prediccion_registrar("Voltia Energía anuncia su entrada en Portugal antes del 31/03/2027",
                               "Nota de prensa, web en portugués con contratación activa o registro en Portugal", 0.7,
                               "2027-03-31", voltia)["id"]
for txt, prob, ok in [("Lumen Hogar sube tarifas en otoño", 0.75, True), ("Voltia Energía lanza app propia en 2026", 0.6, False),
                      ("Nova Watt capta financiación antes de octubre", 0.3, False)]:
    pid = g.prediccion_registrar(txt, "Comprobable con publicación oficial o web del competidor", prob, str(hoy), None)["id"]
    g.prediccion_resolver(pid, ok, e4, "DW-14")

boletin = {
    "titulo": f"Semana {hoy.isocalendar().week} · Voltia apunta a Portugal y Lumen sube precios",
    "desde": str(hoy - timedelta(days=7)), "hasta": str(hoy),
    "resumen": [
        "Voltia Energía prepara probablemente su entrada en Portugal (70 %): 7 ofertas comerciales en Lisboa, web en portugués y ampliación de capital de 12 M€.",
        "Lumen Hogar sube sus tarifas un 6 % de media y sus reseñas negativas por precio pasan del 18 % al 31 %: ventana de captación.",
        "Nova Watt, nueva comercializadora constituida en Madrid: entrante a vigilar.",
    ],
    "secciones": [
        {"titulo": "Movimientos de la competencia", "items": [
            {"titular": "Voltia Energía prepara su entrada en Portugal", "probabilidad": 0.7, "prioridad": "alta",
             "lectura": "La contratación comercial concentrada en Lisboa, 42 páginas nuevas en portugués y una ampliación de capital la misma semana son coherentes con una apertura; la alternativa de refuerzo en España queda refutada por la ubicación de las ofertas.",
             "implicacion": "Nuestras cuentas en Portugal quedan expuestas en las renovaciones de Q1.",
             "accion": "Comercial: adelantar las renovaciones portuguesas de Q1 antes del 30/11.",
             "entidades": [voltia], "evidencias": [e1, e2, e3]},
            {"titular": "Lumen Hogar sube tarifas y su clientela lo nota", "prioridad": "alta",
             "lectura": "Cuatro subidas en su página de tarifas (6 % de media) acompañadas de una campaña que insiste en la «tarifa estable» y de un salto de las reseñas negativas por precio.",
             "implicacion": "Clientes de Lumen sensibles al precio son captables en las próximas semanas.",
             "accion": "Marketing: campaña de portabilidad dirigida a clientes de Lumen durante noviembre.",
             "entidades": [lumen], "evidencias": [e4, e5, e6]}]},
        {"titulo": "Mercado y señales tempranas", "items": [
            {"titular": "Nova Watt: nueva comercializadora en Madrid", "prioridad": "media",
             "lectura": "Constituida esta semana con objeto social de comercialización de energía y autoconsumo; aún sin web ni actividad comercial visible.",
             "implicacion": "Posible competidor en autoconsumo residencial a medio plazo.",
             "accion": "Vigilancia: dar de alta su dominio y su ATS cuando aparezcan.", "entidades": [nova], "evidencias": [e7]},
            {"titular": "Voltia Energía gana un contrato municipal de 1,4 M€", "prioridad": "baja",
             "lectura": "Primera adjudicación pública de Voltia en suministro a edificios municipales.",
             "implicacion": "Empieza a competir en el canal público, donde hoy no estamos presentes.",
             "entidades": [voltia], "evidencias": [e8]}]},
    ],
    "predicciones": [p_new], "incluir_track_record": True, "firma": "Dirección de Inteligencia",
}
r = D.boletin_preparar("semanal", "direccion", boletin, cwp_ctx=CTX)
assert r["ok"], r
v = D.boletin_verificar(r["boletin_id"], cwp_ctx=CTX)
assert v["ok"], v
s = D.boletin_enviar(r["boletin_id"], cwp_ctx=CTX)
html = D.boletin_obtener(r["boletin_id"], "html", cwp_ctx=CTX)["contenido"]
salida = Path(sys.argv[1] if len(sys.argv) > 1 else "boletin-demo.html")
salida.write_text(html, encoding="utf-8")
print("verificación:", "OK", "| avisos:", v["avisos"], "| envío:", s["enviados"], "emails →", d / "salida")
print(salida)
