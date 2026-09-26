#!/usr/bin/env python3
"""Seed del agente Mario (consulta de activos): MCP, capacidades y conocimiento iniciales."""
from __future__ import annotations

import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from app.core.database import SessionLocal
from app.models.agent import Agent, AgentMcpGrant
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool
from app.models.skill import Skill
from app.models.knowledge_doc import KnowledgeDoc
from app.services.knowledge_area_service import grant_general_read_if_needed
from app.services.published_examples import EXAMPLE_CODE_FORMAT

AGENT = {
    "slug": "chatbot_npl",
    "name": "Mario - Consulta de Activos",
    "icon": "🏠",
    "type": "own",
    "mode": "reactive",
    "owner": "Aliseda · por confirmar",
    "alcance": ["Aliseda", "Anticipa"],
    "status": "prototipo",
    "enabled": True,
    "mission": (
        "Responde consultas en lenguaje natural sobre activos identificados por su ID Prinex. "
        "Devuelve solo la información solicitada, con datos reales, recordando el activo en consulta. "
        "Nunca expongas datos personales."
    ),
    "reglas": [
        "Responder siempre en español.",
        "No inventar: solo datos de las tools. Si no hay dato, decirlo.",
        "Enmascarar PII de personas (nombres, teléfonos, emails, identificaciones). La dirección del activo no es PII.",
        "No responder fuera de ámbito (solo activos).",
        "Si no se indica código, usar el último activo en contexto.",
    ],
    "trigger_config": {
        "type": "event",
        "schedule": "Bandeja · mensaje entrante",
        "welcome": (
            "Puedo consultar un activo por ID Prinex o buscar inventario por provincia, "
            "tipo (VI/AP) y fragmento de código. Devuelvo solo lo que pides, con datos reales. "
            "Nunca expongo datos personales."
        ),
        "suggestions": [
            "¿Hay viviendas en Valladolid?",
            "Dime el estado del activo 796-404",
            "¿Está okupado?",
            "¿Tiene expedientes judiciales?",
        ],
    },
    "checkpoint_config": {"type": "none"},
    "routing_users": [],
    "skill_slugs": [
        "interpretar_consulta_activo",
        "responder_estado_activo",
        "responder_ocupacion",
        "responder_expedientes_judiciales",
        "enmascarar_pii",
    ],
    "knowledge_slugs": [
        "ontologia_activo_npl",
        "politica_pii",
        "formato_respuesta_npl",
        "glosario_activo",
    ],
    "mcp_grants": {"activos": "all", "prinex": "all", "judicial": "all", "ocupacion": "all"},
}

MCP_SERVERS = [
    {
        "slug": "activos",
        "name": "Activos",
        "domain": "Ficha del inmueble (NewMMT)",
        "accent": "teal",
        "host": "ALSMSSQLPROAZ01",
        "port": 8080,
        "path": "/mcp/activos",
        "tools": [
            {"slug": "get_ficha", "name": "get_ficha_activo", "desc": "Ficha general: tipología, dirección, superficie."},
        ],
    },
    {
        "slug": "prinex",
        "name": "Prinex",
        "domain": "Datos de cartera (Anticipa / Aliseda)",
        "accent": "blue",
        "host": "ALSMSSQLPROAZ01",
        "port": 8080,
        "path": "/mcp/prinex",
        "tools": [
            {"slug": "get_cartera", "name": "get_cartera_activo", "desc": "Datos del activo en cartera."},
            {"slug": "list_estados", "name": "list_estados_activo", "desc": "Estados operativos del activo."},
        ],
    },
    {
        "slug": "judicial",
        "name": "Judicial / SAE",
        "domain": "Expedientes judiciales",
        "accent": "violet",
        "host": "ALSMSSQLPROAZ01",
        "port": 8080,
        "path": "/mcp/judicial",
        "tools": [
            {"slug": "list_exp", "name": "list_expedientes_sae", "desc": "Expedientes: tipo, fase, juzgado."},
            {"slug": "get_exp", "name": "get_expediente_sae", "desc": "Detalle: procedimiento, procurador, estado."},
        ],
    },
    {
        "slug": "ocupacion",
        "name": "Ocupación / GDP",
        "domain": "Posesión y ocupación",
        "accent": "amber",
        "host": "ALSMSSQLPROAZ01",
        "port": 8080,
        "path": "/mcp/ocupacion",
        "tools": [
            {"slug": "get_pos", "name": "get_posesion", "desc": "Ocupación: familias, tiempo, servicios, causa."},
            {"slug": "list_inf", "name": "list_informes_ocupacionales", "desc": "Informes ocupacionales (GDP_INFORMES)."},
            {"slug": "list_occ", "name": "list_ocupantes", "desc": "Recuento de ocupantes y menores."},
        ],
    },
]

SKILLS = [
    {
        "slug": "interpretar_consulta_activo",
        "name": "Interpretar consulta de activo",
        "summary": "Núcleo conversacional: entiende la pregunta, identifica el activo (ID Prinex) y decide qué tools invocar.",
        "description": "Equivale al function calling gobernado: comprensión de lenguaje natural + selección de fuentes.",
        "flujo": ["Parsear pregunta y extraer ID Prinex o usar contexto.", "Clasificar intención (estado, ocupación, judicial).", "Invocar tools MCP autorizadas."],
        "reglas": [{"label": "Contexto", "detail": "Recordar el activo en consulta entre mensajes."}],
        "required_tools": [{"mcp": "activos", "tool": "get_ficha"}],
        "guardrails": ["No invocar tools fuera de permisos del agente."],
        "knowledge_slugs": ["formato_respuesta_npl", "glosario_activo"],
    },
    {
        "slug": "responder_estado_activo",
        "name": "Responder estado del activo",
        "summary": "Estado general, ubicación y estado legal. Usa Activos y Prinex.",
        "description": "Redacta respuesta parcial con solo lo solicitado sobre estado del inmueble.",
        "flujo": ["get_ficha_activo + list_estados_activo.", "Componer respuesta en español."],
        "required_tools": [{"mcp": "activos", "tool": "get_ficha"}, {"mcp": "prinex", "tool": "list_estados"}],
        "knowledge_slugs": ["ontologia_activo_npl"],
    },
    {
        "slug": "responder_ocupacion",
        "name": "Responder ocupación",
        "summary": "Familias, tiempo, servicios, causa, habitabilidad. Usa Ocupación/GDP.",
        "description": "Cubre preguntas tipo «¿está okupado?», «¿cuánta gente vive?», servicios, etc.",
        "flujo": ["get_posesion (+ informes si aplica).", "Aplicar enmascarado PII antes de responder."],
        "required_tools": [{"mcp": "ocupacion", "tool": "get_pos"}],
        "guardrails": ["PII obligatoria enmascarada."],
        "knowledge_slugs": ["ontologia_activo_npl", "politica_pii"],
    },
    {
        "slug": "responder_expedientes_judiciales",
        "name": "Responder expedientes judiciales",
        "summary": "Juzgado, procedimiento y fase. Usa Judicial/SAE.",
        "description": "Lista y detalla expedientes del activo sin exponer intervinientes en claro.",
        "flujo": ["list_expedientes_sae.", "Enmascarar procuradores e intervinientes."],
        "required_tools": [{"mcp": "judicial", "tool": "list_exp"}],
        "knowledge_slugs": ["ontologia_activo_npl", "politica_pii"],
    },
    {
        "slug": "enmascarar_pii",
        "name": "Enmascarar PII (guardarraíl)",
        "summary": "Guardarraíl transversal: detecta y enmascara datos personales antes de responder.",
        "description": "Crítico en GDP y SAE. Se aplica a toda salida conversacional.",
        "flujo": ["Detectar PII según política.", "Sustituir por marcador [dato personal]."],
        "reglas": [{"label": "Siempre activo", "detail": "No hay excepciones en respuestas al usuario."}],
        "guardrails": ["Los logs de auditoría tampoco registran PII en claro."],
        "knowledge_slugs": ["politica_pii"],
    },
]

KNOWLEDGE = [
    {
        "slug": "ontologia_activo_npl",
        "name": "Ontología del activo (por fuente)",
        "type": "criterio",
        "summary": "Diccionario de campos por fuente (NewMMT/Prinex/SAE/GDP): qué significa cada campo y qué pregunta responde.",
        "when_use": ["Consulta por concepto de negocio sin enseñar la BD."],
        "not_for": ["Datos en tiempo real → MCP."],
        "excerpt": "POSESION → familias, tiempo ocupación, servicios agua/luz, causa…",
        "updated_by": "Plataforma Kiril",
        "editable": "auditado",
        "skill_slugs": ["responder_estado_activo", "responder_ocupacion", "responder_expedientes_judiciales"],
    },
    {
        "slug": "politica_pii",
        "name": "Política de PII",
        "type": "politica",
        "summary": "Qué es dato personal y cómo enmascararlo. Crítico en ocupantes (GDP) e intervinientes (SAE).",
        "when_use": ["Toda respuesta al usuario en la bandeja de consultas."],
        "excerpt": "Personas: nombres, teléfonos, emails, identificaciones → [dato personal]. Ubicación del activo visible.",
        "updated_by": "RSEG · borrador",
        "editable": "auditado",
        "skill_slugs": ["enmascarar_pii", "responder_ocupacion", "responder_expedientes_judiciales"],
    },
    {
        "slug": "formato_respuesta_npl",
        "name": "Formato de respuesta",
        "type": "criterio",
        "summary": "System prompt destilado: idioma, tono, solo lo solicitado, no inventar, no salir de ámbito.",
        "when_use": ["Toda interacción conversacional."],
        "excerpt": "Español · conciso · sin volcar todas las cards · sin SQL al usuario.",
        "updated_by": "Plataforma Kiril",
        "editable": "sí",
        "skill_slugs": ["interpretar_consulta_activo"],
    },
    {
        "slug": "glosario_activo",
        "name": "Glosario del activo",
        "type": "glosario",
        "summary": "Prefijos ID Prinex (AP/VI), REO, colateral, estados del activo.",
        "when_use": ["Desambiguación de términos en preguntas naturales.", "Búsqueda por parking o vivienda."],
        "excerpt": (
            f"AP = Parking. VI = Vivienda. ID Prinex formato {EXAMPLE_CODE_FORMAT}. "
            "search_activos con prefijo AP/VI o tipologia parking/vivienda. REO, EH, posesión, okupación…"
        ),
        "updated_by": "Plataforma Kiril",
        "editable": "sí",
        "skill_slugs": ["interpretar_consulta_activo"],
    },
]


def main() -> None:
    db = SessionLocal()
    try:
        if db.query(Agent).filter(Agent.slug == AGENT["slug"]).first():
            print("Seed consulta de activos: ya existe chatbot_npl, omitiendo.")
            return

        knowledge_by_slug: dict[str, KnowledgeDoc] = {}
        for k in KNOWLEDGE:
            doc = KnowledgeDoc(
                slug=k["slug"],
                name=k["name"],
                type=k["type"],
                version="v1",
                status="publicado",
                updated_label="18/06",
                updated_by=k.get("updated_by"),
                summary=k.get("summary"),
                when_use=k.get("when_use", []),
                not_for=k.get("not_for", []),
                excerpt=k.get("excerpt"),
                editable=k.get("editable"),
                history=[{"v": "v1", "date": "18/06", "by": "Kiril", "note": "Alta inicial consulta de activos"}],
            )
            db.add(doc)
            knowledge_by_slug[k["slug"]] = doc
        db.flush()

        skills_by_slug: dict[str, Skill] = {}
        for s in SKILLS:
            skill = Skill(
                slug=s["slug"],
                name=s["name"],
                version="v1",
                status="prototipo",
                owner="Plataforma Kiril",
                summary=s.get("summary"),
                description=s.get("description"),
                flujo=s.get("flujo", []),
                reglas=s.get("reglas", []),
                required_tools=s.get("required_tools", []),
                guardrails=s.get("guardrails", []),
            )
            for kid in s.get("knowledge_slugs", []):
                if kid in knowledge_by_slug:
                    skill.knowledge_docs.append(knowledge_by_slug[kid])
            db.add(skill)
            skills_by_slug[s["slug"]] = skill
        db.flush()

        mcp_by_slug: dict[str, McpServer] = {}
        for m in MCP_SERVERS:
            server = McpServer(
                slug=m["slug"],
                name=m["name"],
                domain=m["domain"],
                accent=m["accent"],
                host=m["host"],
                port=m["port"],
                path=m["path"],
                tls=True,
                status="activo",
                last_sync="modo simulado",
                simulated=True,
            )
            for t in m["tools"]:
                server.tools.append(
                    McpTool(
                        slug=t["slug"],
                        name=t["name"],
                        description=t["desc"],
                        governance="read",
                    )
                )
            db.add(server)
            mcp_by_slug[m["slug"]] = server
        db.flush()

        agent = Agent(
            slug=AGENT["slug"],
            name=AGENT["name"],
            icon=AGENT["icon"],
            type=AGENT["type"],
            mode=AGENT["mode"],
            owner=AGENT["owner"],
            alcance=AGENT["alcance"],
            status=AGENT["status"],
            enabled=AGENT["enabled"],
            mission=AGENT["mission"],
            reglas=AGENT["reglas"],
            trigger_config=AGENT["trigger_config"],
            checkpoint_config=AGENT["checkpoint_config"],
            routing_users=AGENT["routing_users"],
        )
        for sid in AGENT["skill_slugs"]:
            if sid in skills_by_slug:
                agent.skills.append(skills_by_slug[sid])
        db.add(agent)
        db.flush()
        grant_general_read_if_needed(db, agent, AGENT["knowledge_slugs"])
        for mslug, level in AGENT["mcp_grants"].items():
            if mslug in mcp_by_slug:
                agent.mcp_grants.append(
                    AgentMcpGrant(mcp_server_id=mcp_by_slug[mslug].id, access_level=level)
                )
        db.commit()
        print("Seed consulta de activos: chatbot_npl + 4 MCP + 5 skills + grant de conocimiento.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
