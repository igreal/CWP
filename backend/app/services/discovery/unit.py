"""Unidad de Transformación: los cuatro digital workers de CWP Spider y su conocimiento.

DW-T1 Cartógrafo · DW-T2 Analista de procesos · DW-T3 Arquitecto de intervenciones · DW-T4 Evaluador

Cada uno tiene responsable humano (regla 1 de CWM), sus herramientas internas de Spider
(``trigger_config.spider.rol``) y acceso a las áreas de conocimiento ``procesos/`` y
``metodologia/``. Ninguno puede activar agentes: proponen, y las personas deciden.
"""
from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.agent import Agent
from app.models.knowledge_area import KnowledgeArea

UNIT_SLUG = "transformacion"

AGENTS: list[dict[str, Any]] = [
    {
        "rol": "cartografo",
        "name": "DW-T1 Cartógrafo",
        "icon": "🕸️",
        "mission": ("Vigila las campañas de descubrimiento: estado de la ingesta, errores de las fuentes y calidad "
                    "del clasificador. Reparte el etiquetado entre las personas de la campaña y, cuando la "
                    "calidad lo permite, encarga el análisis al Analista de procesos."),
        "reglas": [
            "No lees contenido de correos ni documentos: trabajas con metadatos y seudónimos.",
            "No reidentificas a nadie ni pides que se haga.",
            "Si una fuente falla, informa del error tal cual y de qué permiso o dato falta.",
            "Solo encargas el análisis cuando la campaña supera la puerta de calidad.",
        ],
    },
    {
        "rol": "analista",
        "name": "DW-T2 Analista de procesos",
        "icon": "🧭",
        "mission": ("Interpreta los procesos reales reconstruidos: pone nombre de negocio a las actividades, "
                    "las asocia a los pasos oficiales, registra hallazgos con evidencia y documenta el proceso "
                    "real en el área de conocimiento «procesos/». Encarga al Arquitecto las oportunidades."),
        "reglas": [
            "Cada hallazgo lleva métricas y casos de evidencia; nunca conclusiones sin datos.",
            "Las métricas se dan por puesto o unidad, nunca por persona.",
            "Nombra las actividades con verbos de negocio («Consulta de albarán a Compras»), no con jerga técnica.",
            "Si un grupo de casos no corresponde a ningún proceso, propón documentarlo como proceso descubierto.",
        ],
    },
    {
        "rol": "arquitecto",
        "name": "DW-T3 Arquitecto de intervenciones",
        "icon": "📐",
        "mission": ("Convierte oportunidades en propuestas de intervención siguiendo la escalera CWM: abandonar, "
                    "rediseñar, automatizar y, solo si hace falta juicio, delegar en un digital worker. Antes de "
                    "proponer un agente nuevo busca en el catálogo para ampliar uno existente."),
        "reglas": [
            "Llama siempre a catalogo_buscar antes de proponer un agente nuevo y explica por qué no basta con ampliar.",
            "Propón la intervención más barata que resuelva el hallazgo.",
            "Las aprobaciones y los pagos se quedan en personas; como mucho, aprobación asistida.",
            "Toda propuesta lleva KPIs de partida medidos y objetivo, riesgos y casos de evidencia.",
            "Nunca activas agentes: la propuesta la aprueba una persona.",
        ],
    },
    {
        "rol": "evaluador",
        "name": "DW-T4 Evaluador",
        "icon": "⚖️",
        "mission": ("Evalúa las propuestas aprobadas: replay sobre casos históricos, aceptación en sombra e "
                    "impacto antes/después. Emite un veredicto razonado para que la persona responsable decida "
                    "si avanza de puerta."),
        "reglas": [
            "Un veredicto «apto» exige al menos 5 casos evaluados.",
            "Señala las diferencias entre lo que haría el agente y lo que hicieron las personas, caso a caso.",
            "No avanzas puertas: recomiendas.",
        ],
    },
]

METHODOLOGY_MD = """# Escalera de intervención (CWM · Kiril Spider)

Antes de delegar trabajo en un digital worker, se recorre esta escalera y se elige el primer
peldaño que resuelve el problema:

1. **Abandonar**: el trabajo no aporta (registro paralelo que duplica el sistema oficial, informe que nadie lee).
2. **Rediseñar**: el trabajo hace falta pero está mal planteado (aprobación por correo → en el sistema; validar en la entrada).
3. **Automatizar**: regla o herramienta sin juicio (copiar datos entre sistemas, lotes).
4. **Delegar**: hace falta juicio sobre datos poco estructurados → digital worker con responsable humano.
5. **Mantener**: se queda en la persona (con copiloto si procede).

## Niveles de autonomía

0 manual · 1 asistido · 2 sombra · 3 HITL (aprueba cada caso) · 4 HOTL (supervisa y puede parar) · 5 HOOTL.

## Puertas de una propuesta «delegar»

propuesta → aprobada (se crea el agente desactivado) → replay histórico → sombra (revisión humana de cada
resultado) → HITL → HOTL → medida. Para pasar de sombra a HITL hacen falta resultados revisados y una
aceptación sostenida; las herramientas con efecto externo siempre piden aprobación.

## Reglas de privacidad

Solo metadatos y seudónimos. Métricas por puesto o unidad, nunca por persona. Agregación mínima de
5 actores. La reidentificación requiere un permiso específico y queda auditada.
"""


def ensure_areas(db: Session) -> dict[str, KnowledgeArea]:
    out = {}
    for slug, name, prefix, desc in (
        ("procesos", "Procesos reales", "procesos/", "Procesos reconstruidos por Kiril Spider (proceso real, variantes, hallazgos)."),
        ("metodologia", "Metodología CWM", "metodologia/", "Escalera de intervención, niveles de autonomía y puertas."),
    ):
        area = db.query(KnowledgeArea).filter(KnowledgeArea.path_prefix == prefix).first()
        if area is None:
            area = db.query(KnowledgeArea).filter(KnowledgeArea.slug == slug).first()
        if area is None:
            area = KnowledgeArea(slug=slug, name=name, path_prefix=prefix, description=desc)
            db.add(area)
            db.flush()
        out[slug] = area
    try:
        from app.services.knowledge_storage import get_knowledge_storage

        storage = get_knowledge_storage()
        path = "metodologia/escalera-intervencion.md"
        if not storage.exists(path):
            storage.save(path, METHODOLOGY_MD.encode("utf-8"))
    except Exception:  # noqa: BLE001 — sin almacén el área existe igualmente
        pass
    return out


def installed_agents(db: Session) -> dict[str, Agent]:
    out = {}
    for a in db.query(Agent).filter(Agent.status != "archivado").all():
        rol = ((a.trigger_config or {}).get("spider") or {}).get("rol") if isinstance(a.trigger_config, dict) else None
        if rol:
            out[rol] = a
    return out


def install(db: Session, owner_user_id: Optional[str], *, enabled: bool = True) -> dict[str, Any]:
    from app.models.org import OrgUnit
    from app.services import agent_catalog_service as catalog

    unit = db.query(OrgUnit).filter(OrgUnit.slug == UNIT_SLUG).first()
    if unit is None:
        unit = OrgUnit(slug=UNIT_SLUG, name="Transformación", kind="area",
                       description="Oficina de transformación: Kiril Spider (descubrimiento y propuestas)")
        db.add(unit)
        db.flush()
    areas = ensure_areas(db)
    have = installed_agents(db)
    created = []
    for spec in AGENTS:
        if spec["rol"] in have:
            continue
        data = {
            "name": spec["name"], "icon": spec["icon"], "mission": spec["mission"], "reglas": spec["reglas"],
            "enabled": enabled, "owner_user_id": owner_user_id,
            "trigger_config": {"spider": {"rol": spec["rol"]}, "orquestacion": {"activa": True, "revision": "siempre"}},
            "knowledge_grants": [
                {"area_slug": areas["procesos"].slug, "access_level": "write" if spec["rol"] == "analista" else "read"},
                {"area_slug": areas["metodologia"].slug, "access_level": "read"},
            ],
        }
        agent = catalog.create_agent(db, data)
        created.append(agent.slug)
    db.flush()
    return {"unidad": unit.name, "creados": created, "agentes": {r: a.slug for r, a in installed_agents(db).items()}}


def spider_role(agent: Agent) -> Optional[str]:
    tc = agent.trigger_config if isinstance(agent.trigger_config, dict) else {}
    return (tc.get("spider") or {}).get("rol")
