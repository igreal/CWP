# -*- coding: utf-8 -*-
"""Genera el kit cwp-paquete/1 de Seguros Sol (correduría PYME híbrida)."""
import json, os, re, textwrap, unicodedata

ROOT = "/Users/israel/Documents/CWP_6.0/paquetes/seguros-sol"
PQ = os.path.join(ROOT, "paquete")

def slug(s):
    s = unicodedata.normalize("NFD", s).encode("ascii","ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")

def esc(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text.strip() + "\n")

# ═══ EMPRESA / ESTRUCTURA ═══
EMPRESA = {
    "codigo": "ORG-SEGUROS-SOL",
    "slug": "seguros-sol",
    "version": "1.0.0",
    "cwp_min": "6.0",
    "nombre": "Seguros Sol · Correduría PYME (híbrida)",
    "departamento": "Correduría",
    "sujetos": ["Seguros Sol Correduría de Seguros, S.L."],
    "sector": "Correduría de seguros para PYMES (inscrita en DGSFP, RDL 3/2020)",
    "descripcion": "Correduría híbrida para PYMES: los digital workers hacen captación, tarificación, emisión, cartera y siniestros de primer nivel; los humanos firman el asesoramiento (IDD), aprueban excepciones y llevan los siniestros graves.",
    "salida_principal": "Póliza emitida con asesoramiento IDD firmado por el director técnico",
    "idioma": "es",
    "modelo_ia": {"recomendado": "cloud:gemini", "permitidos": ["cloud:*", "local:*"],
                  "nota": "Datos personales y de seguros: proveedor UE con contrato art. 28 RGPD o modelo local."},
}
UNIDADES = [
    {"id": "U-COM", "nombre": "Comercial y cartera", "responsable": "HUM-02", "color": "#0f766e"},
    {"id": "U-TEC", "nombre": "Técnica y siniestros", "responsable": "HUM-01", "color": "#1d4ed8"},
    {"id": "U-CTL", "nombre": "Control y cumplimiento", "responsable": "HUM-03", "color": "#1f2937"},
]
PUESTOS = [
    {"id": "HUM-01", "nombre": "Director técnico (nivel 1 IDD)", "unidad": "U-TEC",
     "descripcion": "Firma el asesoramiento IDD, aprueba excepciones de suscripción, responde las quejas y lleva los siniestros graves. Supervisa Técnica y siniestros.", "tipo": "interno"},
    {"id": "HUM-02", "nombre": "Comercial-técnico", "unidad": "U-COM",
     "descripcion": "Cierra flotas y colectivos, llama en impagos a partir del segundo aviso y revisa el diagnóstico cuando hay flotas/colectivos. Supervisa Comercial y cartera.", "tipo": "interno"},
    {"id": "HUM-03", "nombre": "Dirección / cumplimiento", "unidad": "U-CTL",
     "descripcion": "Responsable último de la inscripción DGSFP, firma la DEC anual, PBC, RGPD y la auditoría mensual de operaciones. Supervisa Control y cumplimiento.", "tipo": "interno"},
]

# ═══ AGENTES (13 DW) ═══
# (id, slug, nombre, unidad, responsable, mission, que_hace, reglas, nivel_inicial, techo)
A = [
("DW-00","coordinador-correduria","Coordinador de la correduría","U-CTL","HUM-03",
 "Orquesta las colas de trabajo de la correduría: reparte expedientes, vigila SLA, escala bloqueos y coordina al resto de DW.",
 "Revisa las colas por estado y antigüedad; asigna leads y expedientes a los DW adecuados; escala al humano responsable lo que supere su nivel de autonomía; mide tiempos y detecta atascos.",
 "No analiza ni propone seguros: coordina. Solo escala o reasigna; nunca firma ni emite. Registra cada reasignación en el bus.",
 2,3),
("DW-01","captacion-leads","Captación de leads","U-COM","HUM-02",
 "Convierte el tráfico y las campañas en leads registrados: recoge formularios, detecta intención y crea el lead en el CRM.",
 "Lee formularios web, campañas y mensajes de entrada; extrae CIF, actividad y canal; crea el lead en Odoo CRM con la fuente correcta; lo pasa a cualificación.",
 "No promete precio ni cobertura; no contacta más de una vez; respeta RGPD (consentimiento para tratar los datos).",
 2,3),
("DW-02","cualificacion-leads","Cualificación de leads","U-COM","HUM-02",
 "Cualifica cada lead: detecta el tipo de negocio, el ramo probable y si encaja en el canal digital o necesita comercial.",
 "A partir del CIF y el CNAE lee datos públicos (BORME, web, convenio colectivo); clasifica el lead por ramo (RC, multirriesgo, ciber, flotas, colectivos) y tamaño; decide canal: digital para el riesgo estándar, comercial para flotas/colectivos/medianas.",
 "No da precio; si hay flotas o colectivos, lo marca para el comercial; registra la razón de cualificación.",
 2,3),
("DW-03","diagnostico-riesgos","Diagnóstico de riesgos y test de necesidades","U-TEC","HUM-01",
 "Hace el diagnóstico de riesgos del cliente y el test de necesidades exigido por la IDD antes de cotizar.",
 "Lee la ficha del cliente (CIF, CNAE, convenio, plantilla); propone el mapa de riesgos y las coberturas obligatorias por convenio o actividad; rellena el test de necesidades IDD y lo deja listo para revisión.",
 "El test de necesidades se documenta siempre; lo revisa el comercial si hay flotas o colectivos; nunca cierra la recomendación sin datos mínimos.",
 2,3),
("DW-04","cotizacion-comparada","Cotización comparada y análisis objetivo","U-TEC","HUM-01",
 "Cotiza en varias aseguradoras, compara coberturas y precio y prepara la recomendación objetiva que firma el DT.",
 "Envía el cuestionario al tarificador multicompañía; normaliza coberturas, franquicias y exclusiones; detecta solapes y huecos del programa actual; prepara la propuesta con escenarios y la carta de recomendación.",
 "La recomendación final la firma el director técnico, siempre; no emite ni comunica precio al cliente sin esa firma; registra las claves usadas.",
 1,2),
("DW-05","contratacion-emision","Contratación, firma, cobro y emisión","U-TEC","HUM-01",
 "Gestiona la contratación una vez aceptada: solicitud, IPID, mandato, firma, cobro y emisión de la póliza.",
 "Genera la solicitud, la IPID y la carta-mandato; envía a firma electrónica; prepara la domiciliación SEPA o el cobro; emite la póliza cuando la firma está completa; da el alta en Odoo.",
 "emitir, enviar_firma y crear_mandato requieren aprobación humana previa; comprueba que la documentación IDD está completa antes de emitir.",
 1,2),
("DW-06","renovaciones-cartera","Renovaciones y revisión anual","U-COM","HUM-02",
 "Gestiona la cartera: revisa cada póliza 60 días antes del vencimiento y propone renovar o renegociar.",
 "Lista vencimientos a 60 días; compara la póliza con el mercado; alerta si cambió la actividad o la plantilla del cliente; prepara la propuesta de renovación o mejora para el cliente.",
 "El DT valida los cambios de aseguradora; nunca renueva a un precio superior sin avisar al cliente; prioriza retención y mejora de cobertura.",
 2,3),
("DW-07","impagos-devoluciones","Recibos impagados y devoluciones","U-COM","HUM-02",
 "Sigue los recibos impagados: detecta, avisa al cliente, gestiona la devolución y mantiene la cobertura.",
 "Lee los recibos pendientes y devueltos en Odoo; manda el primer y segundo aviso por el canal acordado; registra gestión y resultado; propone regularización o baja si no hay respuesta.",
 "El comercial llama a partir del segundo aviso; no cancela pólizas por impago sin confirmación humana; cuentas de clientes siempre separadas.",
 2,3),
("DW-08","siniestros","Siniestros: apertura, seguimiento y cierre","U-TEC","HUM-01",
 "Abre los siniestros, les da seguimiento con la aseguradora y los cierra documentando el resultado.",
 "Recibe el siniestro por portal, email o WhatsApp; lo abre con la aseguradora; pide la documentación; sigue el expediente hasta cierre; registra tiempos y resultado.",
 "Si el siniestro pasa de 6.000 € o hay daños personales, lo lleva un humano; el DW lo prepara, acompaña y documenta pero no decide.",
 2,3),
("DW-09","quejas-atencion","Quejas y atención al cliente","U-TEC","HUM-01",
 "Atiende consultas y quejas: responde lo operativo y documenta las reclamaciones para el DT.",
 "Recibe el canal de quejas; resuelve consultas operativas (recibos, documentos, estados); registra la reclamación formal con trazabilidad; prepara la respuesta oficial que firma el DT.",
 "Las quejas formales las responde siempre el director técnico; nunca admite culpa ni cuantía sin revisión; escala cualquier amenaza legal.",
 2,3),
("DW-10","documentacion-erp","Alta en el ERP y documentación IDD","U-TEC","HUM-01",
 "Mantiene el ERP al día: cliente, póliza, recibos y expediente IDD completo de cada contratación.",
 "Da de alta en Odoo cliente, póliza y recibos; importa los ficheros EIAC de las aseguradoras; archiva el expediente IDD (test de necesidades, IPID, carta de recomendación, firmas); controla las cuentas separadas de clientes.",
 "No emite ni cobra; valida que el expediente IDD está completo antes de archivar; reporta descuadres a control.",
 2,3),
("DW-11","cumplimiento-dec","Cumplimiento: DEC, formación, RGPD y PBC","U-CTL","HUM-03",
 "Vigila el cumplimiento de la correduría: DEC anual, formación continua, RGPD y prevención de blanqueo.",
 "Prepara la declaración anual DEC; mantiene el plan de formación continua; hace la verificación PBC de clientes según corresponda; vigila consentimientos RGPD; audita operaciones de los otros DW cada mes.",
 "La DEC la firma la dirección; solo reporta y propone; registra hallazgos de la auditoría mensual y escala lo material.",
 2,3),
("DW-12","optimizador-programa","Optimizador de programa de seguros","U-TEC","HUM-01",
 "Analiza el programa de seguros completo de una empresa o grupo y propone la mejor combinación de coberturas y precio.",
 "Lee las pólizas subidas al portal; detecta solapes, huecos y sobreprecios; compara con el mercado; prepara escenarios de optimización (ahorro, cobertura, equilibrio) para que el cliente elija y el DT firme.",
 "El cliente elige el escenario en el portal; el DT firma la recomendación final; el DW prepara el análisis pero no decide ni comunica el precio acordado.",
 2,3),
]

# ═══ SKILLS (~35) ═══
SK = [
"test-necesidades-idd","analisis-objetivo-mercado","mapa-riesgos-cnae","lectura-convenio-colectivo",
"coberturas-obligatorias","cuestionario-rc","cuestionario-multirriesgo","cuestionario-ciber",
"cuestionario-flotas","cuestionario-colectivos","cotizacion-multicompania","comparativa-coberturas",
"propuesta-escenarios","carta-recomendacion","gestion-firma-ipid","carta-mandato","emision-poliza",
"alta-odoo-cliente","expediente-idd","importacion-eiac","deteccion-impago","secuencia-impago",
"renovacion-60d","comparacion-renovacion","apertura-siniestro","seguimiento-siniestro",
"cierre-siniestro","atencion-quejas","escalado-humano","dec-anual","plan-formacion",
"verificacion-pbc","auditoria-operaciones","optimizacion-programa","escenarios-renegociacion",
]

# ═══ PROCESOS P01-P11 (pasos resumidos) ═══
PR = {
"P01":("Captación y cualificación de leads",None,[("Entrada","DW-01","captacion-lead"),("Cualificación","DW-02","cualificacion-leads"),("Lead en CRM","DW-01","alta-odoo-cliente")]),
"P02":("Diagnóstico de riesgos y test de necesidades",None,[("Mapa de riesgos","DW-03","mapa-riesgos-cnae"),("Coberturas obligatorias","DW-03","lectura-convenio-colectivo"),("Test de necesidades","DW-03","test-necesidades-idd"),("Revisión si flotas/colectivos","HUM-02",None)]),
"P03":("Cotización comparada y análisis objetivo",None,[("Cuestionario por ramo","DW-04","cuestionario-rc"),("Cotización multicompañía","DW-04","cotizacion-multicompania"),("Análisis objetivo","DW-04","analisis-objetivo-mercado"),("Carta de recomendación","DW-04","carta-recomendacion"),("Firma del DT","HUM-01",None)]),
"P04":("Contratación: firma, cobro y emisión",None,[("Solicitud e IPID","DW-05","gestion-firma-ipid"),("Mandato","DW-05","carta-mandato"),("Firma","DW-05","gestion-firma-ipid"),("Cobro","DW-05","crear-mandato"),("Emisión","DW-05","emision-poliza")]),
"P05":("Alta en el ERP y documentación IDD",None,[("Alta en Odoo","DW-10","alta-odoo-cliente"),("Importación EIAC","DW-10","importacion-eiac"),("Expediente IDD","DW-10","expediente-idd")]),
"P06":("Renovaciones y revisión anual",None,[("Vencimientos a 60d","DW-06","renovacion-60d"),("Comparación de mercado","DW-06","comparacion-renovacion"),("Validación del DT","HUM-01",None)]),
"P07":("Recibos impagados y devoluciones",None,[("Detección","DW-07","deteccion-impago"),("Secuencia de avisos","DW-07","secuencia-impago"),("Llamada del comercial","HUM-02",None)]),
"P08":("Siniestros: apertura, seguimiento y cierre",None,[("Apertura","DW-08","apertura-siniestro"),("Seguimiento","DW-08","seguimiento-siniestro"),("Si >6.000€ o personales: humano","HUM-01",None),("Cierre","DW-08","cierre-siniestro")]),
"P09":("Quejas y atención al cliente",None,[("Recepción","DW-09","atencion-quejas"),("Registro y respuesta","DW-09","atencion-quejas"),("Respuesta del DT","HUM-01",None)]),
"P10":("Cumplimiento: DEC, formación, RGPD y PBC",None,[("Preparación DEC","DW-11","dec-anual"),("Formación","DW-11","plan-formacion"),("PBC","DW-11","verificacion-pbc"),("Auditoría mensual","DW-11","auditoria-operaciones"),("Firma de la dirección","HUM-03",None)]),
"P11":("Optimización del programa y renegociación",None,[("Análisis de pólizas","DW-12","optimizacion-programa"),("Solapes y huecos","DW-12","comparativa-coberturas"),("Escenarios","DW-12","escenarios-renegociacion"),("El cliente elige","HUM-01",None),("Firma del DT","HUM-01",None)]),
}

# ═══ CANALES ═══
CA = [
{"nombre":"ventas.leads","descripcion":"Leads nuevos y cualificación","aprobacion":False,"suscriptores":["DW-01","DW-02"]},
{"nombre":"ventas.diagnosticos","descripcion":"Diagnósticos de riesgo","aprobacion":False,"suscriptores":["DW-03"]},
{"nombre":"ventas.cotizaciones","descripcion":"Cotizaciones y propuestas","aprobacion":False,"suscriptores":["DW-04","DW-12"]},
{"nombre":"operaciones.emision","descripcion":"Firma, cobro y emisión","aprobacion":True,"suscriptores":["DW-05","DW-10"]},
{"nombre":"cartera.renovaciones","descripcion":"Vencimientos y renovaciones","aprobacion":False,"suscriptores":["DW-06"]},
{"nombre":"cartera.impagos","descripcion":"Recibos impagados","aprobacion":False,"suscriptores":["DW-07"]},
{"nombre":"siniestros.nuevos","descripcion":"Apertura de siniestros","aprobacion":False,"suscriptores":["DW-08"]},
{"nombre":"siniestros.seguimiento","descripcion":"Seguimiento de siniestros","aprobacion":False,"suscriptores":["DW-08"]},
{"nombre":"atencion.quejas","descripcion":"Quejas y atención al cliente","aprobacion":False,"suscriptores":["DW-09"]},
{"nombre":"cumplimiento.alertas","descripcion":"DEC, RGPD, PBC, auditoría","aprobacion":False,"suscriptores":["DW-11"]},
{"nombre":"optimizador.programas","descripcion":"Programas de optimización","aprobacion":False,"suscriptores":["DW-12","DW-04"]},
{"nombre":"control.coordinacion","descripcion":"Coordinación entre agentes","aprobacion":False,"suscriptores":["DW-00"]},
]

# ═══ TAREAS ═══
TA = [
{"id":"T-01","nombre":"Renovaciones a 60 días","agente":"DW-06","cron":"0 8 * * *","zona":"Europe/Madrid","instruccion":"Lista pólizas que vencen en 60 días y prepara comparación de mercado.","activa":False},
{"id":"T-02","nombre":"Recibos impagados diarios","agente":"DW-07","cron":"0 9 * * *","zona":"Europe/Madrid","instruccion":"Detecta recibos impagados y arranca la secuencia de avisos.","activa":False},
{"id":"T-03","nombre":"Seguimiento de siniestros","agente":"DW-08","cron":"0 10 * * *","zona":"Europe/Madrid","instruccion":"Revisa siniestros abiertos y pide estado a las aseguradoras.","activa":False},
{"id":"T-04","nombre":"Leads entrantes","agente":"DW-01","cron":"*/15 * * * *","zona":"Europe/Madrid","instruccion":"Lee formularios y mensajes de entrada y crea leads.","activa":False},
{"id":"T-05","nombre":"Optimizador 120 días","agente":"DW-12","cron":"0 7 1 * *","zona":"Europe/Madrid","instruccion":"Revisa programas de grupos a 120 días del vencimiento agrupado.","activa":False},
{"id":"T-06","nombre":"Auditoría mensual","agente":"DW-11","cron":"0 8 1 * *","zona":"Europe/Madrid","instruccion":"Audita las operaciones del mes de todos los DW.","activa":False},
{"id":"T-07","nombre":"DEC anual","agente":"DW-11","cron":"0 8 1 1 *","zona":"Europe/Madrid","instruccion":"Prepara la declaración anual DEC.","activa":False},
{"id":"T-08","nombre":"Formación trimestral","agente":"DW-11","cron":"0 8 1 */3 *","zona":"Europe/Madrid","instruccion":"Revisa el plan de formación continua del equipo.","activa":False},
{"id":"T-09","nombre":"Coordinación de colas","agente":"DW-00","cron":"0 9 * * 1-5","zona":"Europe/Madrid","instruccion":"Revisa colas, SLA y atascos entre agentes.","activa":False},
{"id":"T-10","nombre":"Importación EIAC","agente":"DW-10","cron":"0 6 * * *","zona":"Europe/Madrid","instruccion":"Importa ficheros EIAC de aseguradoras a Odoo.","activa":False},
]

# ═══ MCP (odoo real + 5 simulados) ═══
MCP_SERV = [
 {"nombre":"mcp-odoo","puerto":8069,"url":"http://odoo:8069/","descripcion":"ERP de la correduría: clientes, pólizas, recibos, siniestros, comisiones y CRM","compartido":True,
  "tools":[{"nombre":"leer_poliza","clase":"lectura"},{"nombre":"alta_poliza","clase":"interna"},{"nombre":"crear_lead","clase":"interna"},{"nombre":"mover_etapa","clase":"interna"},{"nombre":"recibos_pendientes","clase":"lectura"},{"nombre":"leer_cliente","clase":"lectura"},{"nombre":"registrar_siniestro","clase":"interna"},{"nombre":"comisiones_periodo","clase":"lectura"}]},
 {"nombre":"mcp-tarificador","puerto":8160,"url":"http://mcp-tarificador:8160/sse","descripcion":"Tarificación multicompañía de RC, multirriesgo y ciber","compartido":False,
  "tools":[{"nombre":"cotizar","clase":"lectura"},{"nombre":"descargar_proyecto","clase":"lectura"},{"nombre":"emitir","clase":"externa"}]},
 {"nombre":"mcp-eiac","puerto":8161,"url":"http://mcp-eiac:8161/sse","descripcion":"Ficheros estándar EIAC de las aseguradoras (recibos, siniestros, cartera)","compartido":False,
  "tools":[{"nombre":"importar_ficheros_eiac","clase":"interna"},{"nombre":"estado_importacion","clase":"lectura"}]},
 {"nombre":"mcp-firma","puerto":8162,"url":"http://mcp-firma:8162/sse","descripcion":"Firma electrónica de solicitud, IPID y mandato","compartido":False,
  "tools":[{"nombre":"enviar_firma","clase":"externa"},{"nombre":"estado_firma","clase":"lectura"}]},
 {"nombre":"mcp-pagos","puerto":8163,"url":"http://mcp-pagos:8163/sse","descripcion":"Cobro por domiciliación SEPA o tarjeta (cuentas separadas)","compartido":False,
  "tools":[{"nombre":"crear_mandato","clase":"externa"},{"nombre":"estado_cobro","clase":"lectura"}]},
 {"nombre":"mcp-whatsapp","puerto":8164,"url":"http://mcp-whatsapp:8164/sse","descripcion":"Atención y apertura de siniestros por WhatsApp","compartido":False,
  "tools":[{"nombre":"enviar_plantilla","clase":"externa"},{"nombre":"leer_mensajes","clase":"lectura"}]},
]

# ═══ GENERACIÓN ═══
AG = []
for (aid, aslug, nombre, unidad, resp, mission, que_hace, reglas, n_ini, n_techo) in A:
    AG.append({"id": aid, "slug": aslug, "nombre": nombre, "unidad": unidad,
        "responsable": resp, "autonomia_inicial": n_ini, "autonomia_techo": n_techo,
        "skills": [], "tools": [], "mission": mission, "que_hace": que_hace, "reglas": reglas})

# skills por agente (mapeo razonable según proceso)
AG_SK = {
 "DW-00": [], "DW-01": ["alta-odoo-cliente","escalado-humano"],
 "DW-02": ["mapa-riesgos-cnae","lectura-convenio-colectivo","coberturas-obligatorias"],
 "DW-03": ["test-necesidades-idd","mapa-riesgos-cnae","lectura-convenio-colectivo","coberturas-obligatorias"],
 "DW-04": ["cotizacion-multicompania","comparativa-coberturas","analisis-objetivo-mercado","propuesta-escenarios","carta-recomendacion"],
 "DW-05": ["gestion-firma-ipid","carta-mandato","emision-poliza","expediente-idd"],
 "DW-06": ["renovacion-60d","comparacion-renovacion","propuesta-escenarios"],
 "DW-07": ["deteccion-impago","secuencia-impago"],
 "DW-08": ["apertura-siniestro","seguimiento-siniestro","cierre-siniestro","escalado-humano"],
 "DW-09": ["atencion-quejas","escalado-humano"],
 "DW-10": ["alta-odoo-cliente","importacion-eiac","expediente-idd"],
 "DW-11": ["dec-anual","plan-formacion","verificacion-pbc","auditoria-operaciones"],
 "DW-12": ["optimizacion-programa","comparativa-coberturas","escenarios-renegociacion","propuesta-escenarios"],
}
for a in AG: a["skills"] = AG_SK[a["id"]]

agentes_json = [{
 "id": a["id"], "slug": a["slug"], "name": a["nombre"],
 "unidad": a["unidad"], "responsable": a["responsable"],
 "nivel_inicial": f"N{a['autonomia_inicial']}", "techo_autonomia": f"N{a['autonomia_techo']}",
 "system_prompt": a["mission"] + "\n\n" + a["que_hace"] + "\n\n" + a["reglas"],
 "skills": a["skills"], "tools": a["tools"],
} for a in AG]

PJSON = {
 "tipo": "cwp-paquete-organizacion/1", "version": "1.0.0",
 "empresa": EMPRESA, "unidades": UNIDADES, "puestos": PUESTOS,
 "agentes": agentes_json,
 "skills": [{"id": s, "nombre": s.replace("-"," ")} for s in SK],
 "mcp": {"servidores": [{"nombre": s["nombre"], "puerto": s["puerto"], "url": s["url"], "descripcion": s["descripcion"], "compartido": s["compartido"], "tools": s["tools"]} for s in MCP_SERV]},
 "canales": CA,
 "procesos": [{"id": pid, "nombre": nombre, "pasos": [{"paso": p[0], "responsable": p[1], "skill": p[2]} for p in pasos]} for pid,(nombre,_,pasos) in PR.items()],
 "tareas": TA,
 "conocimiento": {"areas": [
   {"id": "KB-ORG", "nombre": "Organización y gobierno"},
   {"id": "KB-NORM", "nombre": "Normativa (RDL 3/2020, IDD, RGPD)"},
   {"id": "KB-PROD", "nombre": "Fichas de producto por ramo"},
   {"id": "KB-TPL", "nombre": "Plantillas (mandato, IPID, carta de recomendación)"},
 ]},
 "configuracion_empresa": {"estado_agentes": "activo", "publicar_skills": True},
}
esc(os.path.join(ROOT, "paquete.json"), json.dumps(PJSON, indent=2, ensure_ascii=False))

# ---- .md ----
def fm(d):
    import json as _j
    lines = []
    for k, v in d.items():
        if isinstance(v, (list, dict)):
            v = _j.dumps(v, ensure_ascii=False)
        elif isinstance(v, str):
            v = _j.dumps(v, ensure_ascii=False)
        lines.append(f"{k}: {v}")
    return "---\n" + "\n".join(lines) + "\n---\n"

# organización
esc(f"{PQ}/00-organizacion/KB-ORG-01-unidades.md", fm({"id":"KB-ORG-01","nombre":"Unidades","tipo":"doc"}) +
  "# Unidades\n\n" + "\n".join(f"- **{u['id']} · {u['nombre']}** (responsable {u['responsable']})" for u in UNIDADES))
esc(f"{PQ}/00-organizacion/KB-ORG-02-puestos-humanos.md", fm({"id":"KB-ORG-02","nombre":"Puestos humanos","tipo":"doc"}) +
  "# Puestos humanos\n\n| ID | Puesto | Unidad | Responsabilidad |\n|---|---|---|---|\n" +
  "\n".join(f"| {h['id']} | {h['nombre']} | {h['unidad']} | {h['descripcion']} |" for h in PUESTOS))
esc(f"{PQ}/00-organizacion/KB-ORG-03-mision.md", fm({"id":"KB-ORG-03","nombre":"Misión","tipo":"doc"}) +
  "# Misión\n\n" + EMPRESA["descripcion"])

# agentes
for a in AG:
    esc(f"{PQ}/01-agentes/{a['id']}-{a['slug']}.md",
        fm({"id":a["id"],"slug":a["slug"],"nombre":a["nombre"],"unidad":a["unidad"],
            "responsable":a["responsable"],"autonomia_inicial":a["autonomia_inicial"],
            "autonomia_techo":a["autonomia_techo"],"skills":a["skills"],"tools":a["tools"]}) +
        f"# {a['id']} · {a['nombre']}\n\n## Misión\n{a['mission']}\n\n## Qué hace\n{a['que_hace']}\n\n## Reglas\n{a['reglas']}\n")

# skills
for s in SK:
    nombre = s.replace("-"," ")
    esc(f"{PQ}/02-skills/{s}.md", fm({"id":s,"nombre":nombre,"tipo":"skill"}) +
        f"# Skill · {nombre}\n\nSkill de la correduría PYME (detalle según el proceso que la usa).\n")

# conocimiento
esc(f"{PQ}/03-conocimiento/KB-NORM-01-rdl-idd.md", fm({"id":"KB-NORM-01","nombre":"RDL 3/2020 e IDD","tipo":"doc"}) +
  "# RDL 3/2020 · IDD\n\nRegulación de la correduría: inscripción DGSFP, asesoramiento independiente, RC profesional, test de necesidades y documentación IDD.")
esc(f"{PQ}/03-conocimiento/KB-PROD-01-ramos.md", fm({"id":"KB-PROD-01","nombre":"Ramos","tipo":"doc"}) +
  "# Ramos\n\nRC, multirriesgo, ciber, flotas/vehículos y colectivos de personas.")
esc(f"{PQ}/03-conocimiento/KB-TPL-01-mandato.md", fm({"id":"KB-TPL-01","nombre":"Carta-mandato","tipo":"doc"}) +
  "# Carta-mandato\n\nMandato del cliente a la correduría para gestionar su programa de seguros.")

# SOP
for pid,(nombre,_,pasos) in PR.items():
    tabla = "\n".join(f"| {i+1} | {p[0]} | {p[1]} | {p[2] or ''} | {i+2 if i+1<len(pasos) else ''} | |" for i,p in enumerate(pasos))
    esc(f"{PQ}/04-sop/{pid}-{slug(nombre)}.md",
        fm({"id":pid,"proceso":pid,"nombre":nombre,"tipo":"procedimiento"}) +
        f"# {pid} · {nombre}\n\n| # | Paso | Responsable | Skill | Siguiente | Autonomía |\n|---|---|---|---|---|---|\n{tabla}\n")

# tareas.yaml + mcp.yaml
ty = "tareas:\n" + "".join(f"  - id: {t['id']}\n    nombre: {t['nombre']}\n    agente: {t['agente']}\n    cron: \"{t['cron']}\"\n    zona: {t['zona']}\n    activa: {t['activa']}\n    instruccion: {t['instruccion']}\n" for t in TA)
esc(f"{PQ}/05-tareas/tareas.yaml", ty)
my = "mcp:\n" + "".join(f"  - id: {s['nombre']}\n    puerto: {s['puerto']}\n    url: {s['url']}\n    descripcion: {s['descripcion']}\n" for s in MCP_SERV)
esc(f"{PQ}/06-mcp/mcp.yaml", my)

# implantación
esc(f"{PQ}/07-implantacion/implantacion.md", "# Implantación\n\nSeguros Sol · correduría PYME híbrida. 3 departamentos, 3 humanos, 13 digital workers. Odoo real + 5 MCP simulados.")

import zipfile
zpath = "/Users/israel/Downloads/seguros-sol-1.0.0.cwpkg"
with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(os.path.join(ROOT,"paquete.json"), "paquete.json")
    for r,_,fs in os.walk(PQ):
        for fn in fs:
            p = os.path.join(r,fn)
            z.write(p, os.path.relpath(p, ROOT))
print("cwpkg:", zpath, "·", len(zipfile.ZipFile(zpath).namelist()), "ficheros")
