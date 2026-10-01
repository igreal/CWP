#!/usr/bin/env python3
"""Semilla de ejemplo: Gestoría Horizonte (asesoría fiscal, contable y laboral para autónomos y pymes).

Crea el organigrama híbrido (unidades, puestos con job description, personas y digital
workers), cuatro procesos con pasos, esperas, aprobaciones e interacciones, y la
clasificación DARA / autonomía de cada unidad de trabajo para ver el gap de IA.

Solo siembra si no hay ninguna unidad organizativa: no pisa una organización real.
Borrado: consola → Organigrama y Procesos, o vaciar las tablas org_*.
"""
from __future__ import annotations

import sys
import uuid
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from app.core.database import SessionLocal
from app.models.agent import Agent
from app.models.org import OrgPerson, OrgPersonAgent, OrgPosition, OrgProcess, OrgProcessStep, OrgUnit

ORG = "Gestoría Horizonte"

# ── Digital workers ────────────────────────────────────────────────────────────
AGENTS = [
    ("dw_recepcion_documental", "DW-01 Recepción documental", "activo", True,
     "Recibir facturas, tickets y extractos de los clientes, clasificarlos, extraer sus datos y dejarlos "
     "registrados en contabilidad para revisión del técnico."),
    ("dw_conciliacion", "DW-02 Conciliación bancaria", "prototipo", False,
     "Casar movimientos bancarios con facturas y asientos, y proponer al técnico los que no cuadran."),
    ("dw_trimestrales", "DW-03 Preparador de trimestrales", "activo", True,
     "Calcular en sombra los modelos 303 y 130 de cada autónomo, comparar con trimestres anteriores y "
     "preparar el borrador para revisión."),
    ("dw_nominas", "DW-04 Nóminas", "prototipo", False,
     "Recoger las incidencias del mes de cada empresa cliente, revisar variaciones de nómina y enviar "
     "la documentación a la empresa."),
    ("dw_atencion", "DW-05 Primera atención", "activo", True,
     "Identificar al cliente, clasificar su consulta, responder las frecuentes con la base de conocimiento "
     "y derivar el resto al técnico con el caso resumido."),
    ("dw_onboarding", "DW-06 Alta de clientes", "prototipo", False,
     "Pedir y verificar la documentación de alta de un cliente nuevo y preparar su ficha."),
]

# ── Unidades ──────────────────────────────────────────────────────────────────
UNITS = [
    ("direccion", "Dirección", "direccion", None, "Gobierno de la gestoría, cartera y calidad de servicio."),
    ("fiscal", "Fiscal y contable", "area", "direccion", "Contabilidad e impuestos de autónomos y sociedades."),
    ("fiscal-autonomos", "Autónomos", "equipo", "fiscal", "Cartera de autónomos: contabilidad y trimestrales."),
    ("fiscal-sociedades", "Sociedades", "equipo", "fiscal", "Pymes con forma societaria: contabilidad, cierre y cuentas anuales."),
    ("laboral", "Laboral", "area", "direccion", "Nóminas, seguros sociales, contratos y relaciones laborales."),
    ("clientes", "Clientes y comercial", "area", "direccion", "Captación, alta y primera atención de clientes."),
    ("administracion", "Administración y sistemas", "area", "direccion", "Facturación, cobros, sistemas y gobierno de digital workers."),
]


def R(text, dara, cur, tgt, agent=None, pct=None):
    return {"text": text, "dara": dara, "current_level": cur, "target_level": tgt, "agent": agent, "dedicacion_pct": pct}


# code, title, unit, reports_to, mission, description, responsibilities, competencies, kpis, systems
POSITIONS = [
    ("DIR-01", "Dirección general", "direccion", None,
     "Que la gestoría crezca con rentabilidad y sin errores ante la Administración.",
     "Dirige la gestoría, define la cartera de servicios y precios, y responde ante los clientes clave.",
     [
         R("Definir estrategia, cartera de servicios y precios", "mantener", 0, 1, pct=20),
         R("Aprobar precios fuera de tarifa y condiciones especiales", "mantener", 0, 0, pct=10),
         R("Revisar y firmar los casos complejos", "mantener", 1, 1, pct=30),
         R("Seguir los indicadores de la gestoría", "automatizar", 0, 4, pct=10),
         R("Relación con clientes clave", "mantener", 0, 1, pct=30),
     ],
     ["Liderazgo", "Fiscalidad", "Negociación"], ["Margen por cliente", "Retención de clientes", "Sanciones AEAT (0)"], ["CRM", "Cuadro de mando"]),
    ("FIS-01", "Responsable fiscal y contable", "fiscal", "DIR-01",
     "Que todas las obligaciones fiscales y contables de los clientes se cumplan en plazo y sin errores.",
     "Coordina los equipos de autónomos y sociedades, revisa las liquidaciones y fija el criterio técnico.",
     [
         R("Revisar y aprobar las liquidaciones trimestrales", "mantener", 1, 1, pct=30),
         R("Fijar criterio en consultas fiscales no estándar", "mantener", 0, 1, pct=20),
         R("Planificación fiscal de clientes", "mantener", 0, 1, pct=15),
         R("Supervisar calidad y cargas del equipo", "redisenar", 0, 2, pct=15),
         R("Responder requerimientos de la AEAT", "delegar", 0, 3, pct=20),
     ],
     ["Fiscalidad", "Contabilidad", "Gestión de equipos"], ["Trimestrales en plazo", "Requerimientos resueltos"], ["Programa contable", "Sede AEAT"]),
    ("FIS-02", "Técnico/a contable de autónomos", "fiscal-autonomos", "FIS-01",
     "Que la contabilidad y los trimestrales de cada autónomo estén al día y cuadrados.",
     "Lleva la contabilidad de una cartera de autónomos y prepara sus modelos trimestrales.",
     [
         R("Registrar facturas emitidas y recibidas", "delegar", 2, 4, "dw_recepcion_documental", 30),
         R("Conciliar bancos", "delegar", 0, 3, "dw_conciliacion", 15),
         R("Preparar modelos 303 y 130", "delegar", 2, 3, "dw_trimestrales", 20),
         R("Reclamar documentación a los clientes", "delegar", 0, 4, None, 15),
         R("Atender consultas por teléfono", "redisenar", 0, 2, pct=10),
         R("Archivar justificantes en carpetas físicas", "abandonar", 0, 0, pct=10),
     ],
     ["Contabilidad", "IVA e IRPF", "Trato con cliente"], ["Clientes al día", "Errores en liquidación"], ["Programa contable", "Sede AEAT", "Banca online"]),
    ("FIS-03", "Técnico/a contable de sociedades", "fiscal-sociedades", "FIS-01",
     "Que las sociedades cierren el ejercicio y depositen cuentas sin incidencias.",
     "Contabilidad de sociedades, cierre, cuentas anuales e impuesto sobre sociedades.",
     [
         R("Contabilidad corriente de sociedades", "delegar", 1, 3, "dw_recepcion_documental", 35),
         R("Cierre contable y cuentas anuales", "mantener", 1, 1, pct=25),
         R("Preparar el impuesto sobre sociedades", "delegar", 0, 2, None, 20),
         R("Depositar cuentas en el Registro Mercantil", "automatizar", 0, 4, pct=10),
         R("Legalizar libros", "automatizar", 0, 4, pct=10),
     ],
     ["Contabilidad", "Impuesto sobre sociedades"], ["Cuentas depositadas en plazo"], ["Programa contable", "Registro Mercantil"]),
    ("LAB-01", "Responsable laboral", "laboral", "DIR-01",
     "Que las nóminas y los seguros sociales de todas las empresas salgan en plazo y sin errores.",
     "Supervisa el área laboral y atiende inspecciones, conflictos y despidos.",
     [
         R("Supervisar nóminas y seguros sociales", "mantener", 0, 1, pct=30),
         R("Atender inspecciones y conflictos laborales", "mantener", 0, 1, pct=30),
         R("Asesorar en contratación y despidos", "mantener", 0, 1, pct=25),
         R("Actualizar convenios y tablas salariales", "delegar", 0, 3, None, 15),
     ],
     ["Derecho laboral", "Seguridad Social"], ["Nóminas sin incidencia", "Plazo seguros sociales"], ["Programa de nóminas", "Sistema RED"]),
    ("LAB-02", "Técnico/a laboral", "laboral", "LAB-01",
     "Que cada empresa reciba sus nóminas y documentos laborales correctos cada mes.",
     "Calcula nóminas, tramita altas y bajas y prepara contratos.",
     [
         R("Recoger incidencias del mes", "delegar", 1, 4, "dw_nominas", 20),
         R("Calcular y revisar nóminas", "delegar", 1, 3, "dw_nominas", 35),
         R("Altas, bajas y variaciones en la Seguridad Social", "automatizar", 1, 4, pct=15),
         R("Redactar contratos", "delegar", 0, 3, None, 15),
         R("Resolver dudas de empleados de los clientes", "redisenar", 0, 2, pct=15),
     ],
     ["Nóminas", "Seguridad Social"], ["Nóminas en plazo", "Errores por mes"], ["Programa de nóminas", "Sistema RED / SILTRA"]),
    ("CLI-01", "Responsable de clientes y comercial", "clientes", "DIR-01",
     "Captar y mantener clientes rentables.",
     "Capta clientes, prepara propuestas y cuida la relación.",
     [
         R("Captación y entrevistas de necesidades", "mantener", 0, 1, pct=30),
         R("Preparar propuestas y presupuestos", "delegar", 0, 3, None, 25),
         R("Coordinar el alta de clientes nuevos", "delegar", 1, 3, "dw_onboarding", 25),
         R("Medir la satisfacción de clientes", "automatizar", 0, 4, pct=20),
     ],
     ["Venta consultiva", "Conocimiento del servicio"], ["Altas al mes", "Tasa de conversión"], ["CRM"]),
    ("CLI-02", "Atención al cliente", "clientes", "CLI-01",
     "Que ninguna consulta de cliente se pierda ni espere más de un día.",
     "Primera línea de atención: correo, teléfono y presencial.",
     [
         R("Clasificar correo y llamadas entrantes", "delegar", 2, 4, "dw_atencion", 35),
         R("Responder consultas frecuentes", "delegar", 2, 4, "dw_atencion", 25),
         R("Gestionar la agenda de citas", "automatizar", 0, 5, pct=15),
         R("Recoger documentación en mano", "redisenar", 0, 1, pct=15),
         R("Transcribir llamadas en el cuaderno", "abandonar", 0, 0, pct=10),
     ],
     ["Atención al cliente", "Organización"], ["Tiempo de primera respuesta", "Consultas resueltas en primera línea"], ["CRM", "Centralita", "WhatsApp Business"]),
    ("CLI-03", "Comercial junior", "clientes", "CLI-01",
     "Ampliar la captación en Madrid.",
     "Puesto previsto para el plan de crecimiento.",
     [
         R("Prospección de autónomos y pymes", "mantener", 0, 1, pct=60),
         R("Seguimiento de propuestas enviadas", "delegar", 0, 3, None, 40),
     ],
     ["Venta"], ["Reuniones al mes"], ["CRM"]),
    ("ADM-01", "Administración y sistemas", "administracion", "DIR-01",
     "Que la gestoría cobre lo que factura y que sus sistemas y digital workers funcionen.",
     "Facturación a clientes, cobros, sistemas y responsable técnico de la plataforma CWP.",
     [
         R("Facturar a clientes", "automatizar", 1, 5, pct=15),
         R("Gestionar cobros e impagos", "delegar", 0, 3, None, 20),
         R("Mantener sistemas, accesos y copias", "mantener", 0, 1, pct=25),
         R("Gobierno técnico de digital workers en CWP", "mantener", 1, 1, pct=40),
     ],
     ["Administración", "Sistemas"], ["Morosidad", "Disponibilidad de sistemas"], ["CWP", "Programa de facturación"]),
]

# nombre, puesto, sede, [(agente, relación)]
PEOPLE = [
    ("Marta Llorente", "DIR-01", "Valladolid", []),
    ("Javier Ortega", "FIS-01", "Valladolid", [("dw_trimestrales", "responsable")]),
    ("Lucía Pastor", "FIS-02", "Valladolid", [("dw_recepcion_documental", "responsable"), ("dw_trimestrales", "usa")]),
    ("Diego Marín", "FIS-02", "Valladolid", [("dw_conciliacion", "responsable"), ("dw_recepcion_documental", "usa"), ("dw_trimestrales", "usa")]),
    ("Ana Beltrán", "FIS-03", "Madrid", [("dw_recepcion_documental", "usa")]),
    ("Rosa Quintana", "LAB-01", "Madrid", [("dw_nominas", "responsable")]),
    ("Pablo Serrano", "LAB-02", "Madrid", [("dw_nominas", "usa")]),
    ("Elena Gil", "LAB-02", "Madrid", [("dw_nominas", "usa")]),
    ("Sergio Campos", "CLI-01", "Valladolid", [("dw_onboarding", "responsable"), ("dw_atencion", "usa")]),
    ("Nuria Vega", "CLI-02", "Valladolid", [("dw_atencion", "responsable")]),
    ("Tomás Rey", "ADM-01", "Valladolid", [("ciclo_ensayo", "responsable")]),
]


def S(key, name, kind, lane, dara=None, cur=0, tgt=0, agent=None, sla=None, next_=None, tools=None, desc=None, mins=None):
    return {
        "key": key, "name": name, "kind": kind, "lane_key": lane, "dara": dara,
        "current_level": cur, "target_level": tgt, "agent": agent, "sla": sla,
        "next": [{"to": t, "label": l} for t, l in (next_ or [])], "tools": tools or [],
        "description": desc, "duration_min": mins,
    }


def L(key, name, kind, position=None, agent=None):
    return {"key": key, "name": name, "kind": kind, "position": position, "agent": agent}


PROCESSES = [
    {
        "code": "P-01", "name": "Alta de nuevo cliente", "unit": "clientes", "owner": "CLI-01",
        "trigger": "Solicitud de un posible cliente por web, teléfono o correo.",
        "description": "Desde la primera solicitud hasta que el cliente queda dado de alta y operativo.",
        "frequency": "Continuo", "volume_month": 25,
        "lanes": [
            L("cliente", "Cliente", "externo"),
            L("dw_at", "DW-05 Primera atención", "agente", agent="dw_atencion"),
            L("comercial", "Responsable de clientes", "humano", position="CLI-01"),
            L("direccion", "Dirección general", "humano", position="DIR-01"),
            L("dw_onb", "DW-06 Alta de clientes", "agente", agent="dw_onboarding"),
            L("atencion", "Atención al cliente", "humano", position="CLI-02"),
            L("sistemas", "CRM y programa contable", "sistema"),
        ],
        "steps": [
            S("inicio", "Solicitud recibida", "inicio", "cliente"),
            S("clasificar", "Clasificar solicitud y datos de contacto", "tarea", "dw_at", "delegar", 2, 4, "dw_atencion", tools=["CRM"]),
            S("entrevista", "Entrevista de necesidades", "tarea", "comercial", "mantener", 0, 1, mins=45),
            S("propuesta", "Preparar propuesta y presupuesto", "tarea", "comercial", "delegar", 0, 3, mins=60),
            S("tarifa", "¿Precio fuera de tarifa?", "decision", "comercial", "mantener", 0, 0,
              next_=[("aprobar_precio", "Sí"), ("firma", "No")]),
            S("aprobar_precio", "Aprobar precio especial", "aprobacion", "direccion", "mantener", 0, 0, sla="48 h"),
            S("firma", "Esperar aceptación y firma", "espera", "cliente", "automatizar", 0, 4, sla="7 días",
              desc="Recordatorios automáticos al cliente."),
            S("documentacion", "Pedir documentación (DNI, escrituras, certificados)", "tarea", "dw_onb", "delegar", 1, 4, "dw_onboarding"),
            S("kyc", "Verificar documentación y prevención de blanqueo", "tarea", "atencion", "redisenar", 0, 3, "dw_onboarding",
              desc="Hoy lo revisa una persona documento a documento; se rediseña como lista de verificación que prepara el DW y firma una persona."),
            S("alta", "Alta en CRM y programa contable", "accion", "sistemas", "automatizar", 0, 5, tools=["CRM", "Programa contable"]),
            S("bienvenida", "Llamada de bienvenida", "tarea", "comercial", "mantener", 0, 0, mins=15),
            S("archivo", "Imprimir y archivar contrato firmado", "tarea", "atencion", "abandonar", 0, 0),
            S("fin", "Cliente activo", "fin", "cliente"),
        ],
    },
    {
        "code": "P-02", "name": "Liquidación trimestral de IVA e IRPF", "unit": "fiscal-autonomos", "owner": "FIS-01",
        "trigger": "Apertura del trimestre (1 de abril, julio, octubre y enero).",
        "description": "Modelos 303 y 130 de la cartera de autónomos, desde la documentación hasta la presentación.",
        "frequency": "Trimestral", "volume_month": 60,
        "lanes": [
            L("cliente", "Cliente autónomo", "externo"),
            L("dw_rec", "DW-01 Recepción documental", "agente", agent="dw_recepcion_documental"),
            L("dw_tri", "DW-03 Preparador de trimestrales", "agente", agent="dw_trimestrales"),
            L("tecnico", "Técnico/a de autónomos", "humano", position="FIS-02"),
            L("responsable", "Responsable fiscal", "humano", position="FIS-01"),
            L("aeat", "AEAT", "externo"),
        ],
        "steps": [
            S("inicio", "Apertura del trimestre", "inicio", "tecnico"),
            S("reclamar", "Reclamar facturas y extractos", "tarea", "tecnico", "delegar", 0, 4, sla="Días 1-5",
              desc="Hoy por correo y teléfono, cliente a cliente."),
            S("espera_doc", "Esperar documentación del cliente", "espera", "cliente", "automatizar", 0, 4, sla="Hasta el día 10"),
            S("registrar", "Registrar facturas emitidas y recibidas", "tarea", "dw_rec", "delegar", 2, 4, "dw_recepcion_documental", tools=["Programa contable"]),
            S("conciliar", "Conciliar bancos", "tarea", "tecnico", "delegar", 0, 3, "dw_conciliacion", tools=["Banca online"], mins=30),
            S("calcular", "Calcular modelos 303 y 130", "tarea", "dw_tri", "delegar", 2, 3, "dw_trimestrales"),
            S("anomalia", "¿Resultado anómalo frente a trimestres anteriores?", "decision", "dw_tri", "delegar", 2, 3, "dw_trimestrales",
              next_=[("revision", "Sí"), ("aprobar", "No")]),
            S("revision", "Revisión técnica del caso", "tarea", "tecnico", "mantener", 1, 1, mins=20),
            S("aprobar", "Aprobar borrador de liquidación", "aprobacion", "responsable", "mantener", 1, 1, sla="24 h"),
            S("borrador", "Enviar borrador al cliente", "tarea", "dw_tri", "delegar", 0, 4, "dw_trimestrales"),
            S("conformidad", "Esperar conformidad del cliente", "espera", "cliente", "automatizar", 0, 4, sla="3 días"),
            S("presentar", "Presentar modelos en la sede de la AEAT", "accion", "aeat", "automatizar", 0, 3, tools=["Sede AEAT"], sla="Día 20"),
            S("archivar", "Archivar justificantes en carpeta física", "tarea", "tecnico", "abandonar", 0, 0),
            S("fin", "Trimestre cerrado", "fin", "tecnico"),
        ],
    },
    {
        "code": "P-03", "name": "Nóminas mensuales", "unit": "laboral", "owner": "LAB-01",
        "trigger": "Cierre de mes de cada empresa cliente.",
        "description": "Nóminas y seguros sociales de las empresas cliente.",
        "frequency": "Mensual", "volume_month": 45,
        "lanes": [
            L("empresa", "Empresa cliente", "externo"),
            L("dw_nom", "DW-04 Nóminas", "agente", agent="dw_nominas"),
            L("tecnico_lab", "Técnico/a laboral", "humano", position="LAB-02"),
            L("programa", "Programa de nóminas", "sistema"),
            L("ss", "Seguridad Social (RED / SILTRA)", "sistema"),
        ],
        "steps": [
            S("inicio", "Cierre de mes", "inicio", "tecnico_lab"),
            S("incidencias", "Recoger incidencias del mes (altas, bajas, horas, IT)", "tarea", "dw_nom", "delegar", 1, 4, "dw_nominas"),
            S("espera_inc", "Esperar incidencias de la empresa", "espera", "empresa", "automatizar", 0, 4, sla="Día 25"),
            S("calcular", "Calcular nóminas", "accion", "programa", "automatizar", 3, 5, tools=["Programa de nóminas"]),
            S("variaciones", "Revisar nóminas con variaciones", "tarea", "dw_nom", "delegar", 0, 3, "dw_nominas"),
            S("validar", "Validar nóminas", "aprobacion", "tecnico_lab", "mantener", 0, 0),
            S("seguros", "Enviar seguros sociales", "accion", "ss", "automatizar", 1, 4, tools=["Sistema RED"]),
            S("enviar", "Enviar nóminas y documentos a la empresa", "tarea", "dw_nom", "delegar", 0, 5, "dw_nominas"),
            S("dudas", "Resolver dudas de empleados", "tarea", "tecnico_lab", "redisenar", 0, 2,
              desc="Preguntas frecuentes en la base de conocimiento y primera respuesta del DW-05."),
            S("fin", "Mes cerrado", "fin", "tecnico_lab"),
        ],
    },
    {
        "code": "P-04", "name": "Consulta de cliente", "unit": "clientes", "owner": "CLI-02",
        "trigger": "Consulta entrante por correo, teléfono o WhatsApp.",
        "description": "Primera atención, resolución y cierre de consultas de clientes.",
        "frequency": "Continuo", "volume_month": 400,
        "lanes": [
            L("cliente", "Cliente", "externo"),
            L("dw_at", "DW-05 Primera atención", "agente", agent="dw_atencion"),
            L("recepcion", "Atención al cliente", "humano", position="CLI-02"),
            L("tecnico", "Técnico/a de autónomos", "humano", position="FIS-02"),
            L("responsable", "Responsable fiscal", "humano", position="FIS-01"),
        ],
        "steps": [
            S("inicio", "Consulta entrante", "inicio", "cliente"),
            S("clasificar", "Identificar cliente y clasificar consulta", "tarea", "dw_at", "delegar", 2, 5, "dw_atencion"),
            S("frecuente", "¿Consulta frecuente con respuesta conocida?", "decision", "dw_at", "delegar", 2, 4, "dw_atencion",
              next_=[("responder_kb", "Sí"), ("derivar", "No")]),
            S("responder_kb", "Responder con la base de conocimiento", "tarea", "dw_at", "delegar", 2, 4, "dw_atencion",
              next_=[("fin", None)]),
            S("derivar", "Derivar al técnico con el caso resumido", "tarea", "dw_at", "delegar", 2, 4, "dw_atencion"),
            S("resolver", "Resolver consulta técnica", "tarea", "tecnico", "mantener", 0, 1, mins=20),
            S("criterio", "¿Criterio fiscal no estándar?", "decision", "tecnico", "mantener", 0, 0,
              next_=[("validar", "Sí"), ("responder", "No")]),
            S("validar", "Validar criterio", "aprobacion", "responsable", "mantener", 0, 0, sla="24 h"),
            S("responder", "Responder y registrar en el CRM", "tarea", "recepcion", "delegar", 0, 3, "dw_atencion", tools=["CRM"]),
            S("cuaderno", "Transcribir llamadas en el cuaderno", "tarea", "recepcion", "abandonar", 0, 0),
            S("fin", "Consulta cerrada", "fin", "cliente"),
        ],
    },
]


def main() -> None:
    db = SessionLocal()
    try:
        if db.query(OrgUnit).first():
            print("Seed organización: ya hay organigrama, omitiendo.")
            return

        agents: dict[str, str] = {}
        for slug, name, status, enabled, mission in AGENTS:
            agent = db.query(Agent).filter(Agent.slug == slug).first()
            if not agent:
                agent = Agent(
                    slug=slug,
                    name=name,
                    type="own",
                    mode="reactive",
                    status=status,
                    enabled=enabled,
                    mission=mission,
                    owner=ORG,
                    alcance=[],
                    reglas=[
                        {"label": "Responsable humano", "detail": "Todo lo que no esté claro se deriva a la persona responsable."},
                        {"label": "Sin invención", "detail": "No inventes datos de clientes ni importes: lo que falte se pide."},
                    ],
                    response_config={},
                    routing_users=[],
                )
                db.add(agent)
                db.flush()
            agents[slug] = agent.id
        existing = db.query(Agent).filter(Agent.slug == "ciclo_ensayo").first()
        if existing:
            agents["ciclo_ensayo"] = existing.id

        units: dict[str, str] = {}
        for i, (slug, name, kind, parent, desc) in enumerate(UNITS):
            u = OrgUnit(slug=slug, name=name, kind=kind, parent_id=units.get(parent), description=desc, sort_order=i)
            db.add(u)
            db.flush()
            units[slug] = u.id

        positions: dict[str, str] = {}
        for i, (code, title, unit, boss, mission, desc, resps, comps, kpis, systems) in enumerate(POSITIONS):
            items = []
            for r in resps:
                items.append(
                    {
                        "id": uuid.uuid4().hex[:12],
                        "text": r["text"],
                        "dara": r["dara"],
                        "current_level": r["current_level"],
                        "target_level": r["target_level"],
                        "agent_id": agents.get(r["agent"]) if r["agent"] else None,
                        "dedicacion_pct": r["dedicacion_pct"],
                    }
                )
            p = OrgPosition(
                code=code, title=title, unit_id=units[unit], reports_to_id=positions.get(boss or ""),
                mission=mission, description=desc, responsibilities=items,
                competencies=comps, kpis=kpis, systems=systems, sort_order=i,
            )
            db.add(p)
            db.flush()
            positions[code] = p.id

        for i, (name, code, site, links) in enumerate(PEOPLE):
            slug = name.lower().split()[0]
            person = OrgPerson(
                full_name=name, email=f"{slug}@gestoriahorizonte.example", position_id=positions[code],
                location=site, sort_order=i,
            )
            db.add(person)
            db.flush()
            for agent_slug, relation in links:
                if agent_slug in agents:
                    db.add(OrgPersonAgent(person_id=person.id, agent_id=agents[agent_slug], relation=relation))

        for i, proc in enumerate(PROCESSES):
            p = OrgProcess(
                code=proc["code"], name=proc["name"], unit_id=units[proc["unit"]],
                owner_position_id=positions[proc["owner"]], trigger=proc["trigger"],
                description=proc["description"], frequency=proc["frequency"],
                volume_month=proc["volume_month"], status="activo", sort_order=i,
                lanes=[
                    {
                        "key": l["key"], "name": l["name"], "kind": l["kind"],
                        "position_id": positions.get(l["position"] or ""),
                        "agent_id": agents.get(l["agent"] or ""),
                    }
                    for l in proc["lanes"]
                ],
            )
            p.steps = [
                OrgProcessStep(
                    position=j, key=s["key"], name=s["name"], kind=s["kind"], lane_key=s["lane_key"],
                    description=s["description"], dara=s["dara"] if s["kind"] not in ("inicio", "fin") else None,
                    current_level=s["current_level"], target_level=s["target_level"],
                    agent_id=agents.get(s["agent"] or ""), tools=s["tools"], sla=s["sla"],
                    duration_min=s["duration_min"], next=s["next"],
                )
                for j, s in enumerate(proc["steps"])
            ]
            db.add(p)

        db.commit()
        print(f"Seed organización: {ORG} creada ({len(UNITS)} unidades, {len(POSITIONS)} puestos, "
              f"{len(PEOPLE)} personas, {len(AGENTS)} digital workers, {len(PROCESSES)} procesos).")
    finally:
        db.close()


if __name__ == "__main__":
    from app.services.tenant_service import default_tenant_scope

    with default_tenant_scope():
        main()
