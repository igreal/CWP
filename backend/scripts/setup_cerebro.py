"""Alta del «segundo cerebro» en una empresa: áreas, skills y agentes.

  python scripts/setup_cerebro.py --empresa 2bajocero --responsable igreal@gmail.com

Crea de forma idempotente:
- áreas de conocimiento ``inbox/`` (cuarentena de lo que entra por el MCP externo)
  y ``sintesis/`` (notas curadas que enlazan fuentes);
- las skills ``sk-responder-con-fuentes`` y ``sk-curar-inbox``;
- el agente «Segundo Cerebro» (chat: responde citando rutas de fuentes) y
  «Curador del cerebro» (revisa inbox/ a diario por tarea programada).

El responsable (--responsable) recibe los resultados del curador en su bandeja.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))


AREAS_EXTRA = [
    ("inbox", "Inbox del cerebro", "inbox/",
     "Cuarentena: todo lo que escriben los LLM externos vía mcp-cerebro aterriza "
     "aquí. El Curador decide qué se integra y dónde. Nada sale de inbox/ al "
     "conocimiento curado sin pasar por él."),
    ("sintesis", "Síntesis", "sintesis/",
     "Notas curadas del segundo cerebro: resúmenes, mapas de temas y enlaces "
     "entre fuentes. Siempre con citas a las rutas de origen."),
    ("wiki", "Wiki del cerebro", "wiki/",
     "Wiki persistente mantenido por el LLM (patrón Karpathy): páginas de "
     "entidades, conceptos, resúmenes de fuentes y consultas archivadas. "
     "Se exporta al vault Obsidian en cada sync (FUENTES_WIKI_EXPORT)."),
]

SKILLS = [
    {
        "slug": "sk-responder-con-fuentes",
        "name": "Responder con fuentes",
        "summary": "Responde preguntas apoyándose en el conocimiento indexado, citando siempre la ruta de cada fuente.",
        "description": (
            "**Cuándo usarla**\n"
            "Cualquier pregunta sobre lo que la persona ha leído, estudiado o guardado.\n\n"
            "**Entradas**\n- Pregunta en lenguaje natural\n\n"
            "**Salidas**\n- Respuesta con citas a rutas (p. ej. `fuentes/formacion/xxx.pdf.md`)\n\n"
            "**Nivel de riesgo**\nBajo: solo lectura y escritura en sintesis/."
        ),
        "flujo": [
            "Reformular la pregunta en 2-4 consultas de búsqueda si es ambigua.",
            "buscar_semantico primero; si no está disponible o devuelve poco, buscar_conocimiento con palabras clave.",
            "leer_conocimiento de las rutas más prometedoras (no citar sin haber leído).",
            "Responder en español claro, citando cada afirmación con su ruta entre paréntesis.",
            "Si conviene, destilar lo hallado en sintesis/ o aprendizajes/ con escribir_conocimiento.",
        ],
        "reglas": [
            "Nunca inventes una fuente: si no aparece en el conocimiento, dilo y sugiere qué falta.",
            "Cita siempre la ruta exacta del documento, no el título suelto.",
            "Las rutas .pdf.md/.docx.md/.xlsx.md ya son texto extraído: léelas directamente.",
            "fuentes/ es de solo lectura: escribe solo en sintesis/, aprendizajes/ o inbox/.",
        ],
        "done_when": {"respuesta_con_citas": True},
        "guardrails": [
            "No mezcles conocimiento de fuentes con opiniones: marca claramente lo que es interpretación tuya.",
        ],
    },
    {
        "slug": "sk-curar-inbox",
        "name": "Curar la bandeja de entrada",
        "summary": "Revisa inbox/, decide qué notas se integran en el conocimiento curado y actualiza los índices.",
        "description": (
            "**Cuándo usarla**\n"
            "En la revisión programada diaria o cuando el responsable la pida.\n\n"
            "**Entradas**\n- Notas nuevas en inbox/\n\n"
            "**Salidas**\n- Notas reclasificadas, integradas o marcadas para descarte\n"
            "- Resumen de la curaduría en la bandeja del responsable\n\n"
            "**Nivel de riesgo**\nBajo-medio: mueve y reescribe conocimiento, nunca lo borra."
        ),
        "flujo": [
            "listar_conocimiento de inbox/ y leer cada nota nueva.",
            "Por cada nota decidir: integrar (mover el contenido al área que corresponda con cita de origen), "
            "fundir en sintesis/ si aporta a un tema existente, o dejar en inbox/ con prefijo `_revisar-` si dudas.",
            "Nunca borres nada: lo que no proceda se marca `_descartar-<nombre>` para que el humano decida.",
            "Cerrar con un resumen: qué entró, dónde quedó, qué queda pendiente.",
        ],
        "reglas": [
            "Conserva el front-matter y la procedencia (quién/cuándo lo guardó) al integrar.",
            "Una nota integrada desaparece de inbox/: su versión curada vive en el área destino.",
            "fuentes/ es de solo lectura: no muevas ni reescribas allí.",
        ],
        "done_when": {"inbox_revisado": True},
        "guardrails": [
            "Ante cualquier duda sobre contenido sensible (salud, finanzas, terceros), deja en inbox/ y avisa.",
        ],
    },
]

AGENTES = [
    {
        "slug_esperado": "segundo_cerebro",
        "name": "Segundo Cerebro",
        "icon": "🧠",
        "mission": (
            "Eres el segundo cerebro de Israel dentro de CWP: el bibliotecario de todo lo que "
            "ha leído, estudiado y guardado durante años (área fuentes/ y resto del conocimiento). "
            "Respondes preguntas citando siempre la ruta exacta de cada fuente, relacionas ideas "
            "entre documentos y destilas lo relevante en sintesis/. Si algo no está en el "
            "conocimiento, lo dices: no improvisas."
        ),
        "reglas": [
            "Toda afirmación sobre el conocimiento lleva cita de ruta (fuentes/…, sintesis/…).",
            "Prefiere buscar_semantico; completa con buscar_conocimiento si falta recall.",
            "fuentes/ es de solo lectura: tus notas van a sintesis/ o aprendizajes/.",
            "Responde en español salvo que te pidan otro idioma.",
        ],
        "write_areas": ["inbox", "sintesis", "aprendizajes", "general", "wiki"],
        "skill_slugs": ["sk-responder-con-fuentes"],
        "trigger_config": None,
    },
    {
        "slug_esperado": "curador_del_cerebro",
        "name": "Curador del cerebro",
        "icon": "🗂️",
        "mission": (
            "Eres el curador del segundo cerebro: revisas la bandeja inbox/ (donde aterriza lo "
            "que guardan los LLM externos) y decides qué se integra en el conocimiento curado, "
            "dónde y con qué forma. Mantienes los índices README de cada área al día y dejas un "
            "resumen de cada curaduría para el responsable."
        ),
        "reglas": [
            "Nunca borres: lo descartable se marca con prefijo `_descartar-` y lo decide el humano.",
            "Cada nota integrada conserva su procedencia (autor/origen/fecha) en front-matter.",
            "fuentes/ es de solo lectura: la gestiona el indexador, no tú.",
            "Termina siempre con un resumen accionable en la bandeja del responsable.",
        ],
        "write_areas": ["inbox", "sintesis", "aprendizajes", "general", "wiki"],
        "skill_slugs": ["sk-curar-inbox"],
        "trigger_config": {
            "programadas": [{
                "id": "TRG-CEREBRO-CURADURIA-DIARIA",
                "cron": "15 7 * * *",
                "timezone": "Europe/Madrid",
                "tarea": ("Revisa inbox/ con la skill sk-curar-inbox: integra lo que proceda en "
                          "sintesis/ o el área adecuada, marca lo dudoso y deja el resumen de la "
                          "curaduría. Si inbox/ está vacía, dilo en una línea."),
                "activa": True,
            }, {
                "id": "TRG-CEREBRO-LINT-SEMANAL",
                "cron": "30 9 * * 0",
                "timezone": "Europe/Madrid",
                "tarea": ("Lint del área wiki/ (schema en fuentes/obsidianmacos/AGENTS.md): "
                          "detecta contradicciones entre páginas, afirmaciones obsoletas, "
                          "huérfanas sin enlaces entrantes y conceptos citados sin página; "
                          "actualiza wiki/index.md y añade una entrada 'lint' a wiki/log.md. "
                          "Cierra sugiriendo preguntas o fuentes que faltan."),
                "activa": True,
            }],
        },
    },
]


def _ensure_skill_area(db) -> str:
    from app.models.skill_area import SkillArea

    row = db.query(SkillArea).filter(SkillArea.slug == "cerebro").first()
    if row is None:
        row = SkillArea(slug="cerebro", name="Segundo cerebro", path="cerebro",
                        description="Skills del segundo cerebro: responder con fuentes y curaduría.")
        db.add(row)
        db.flush()
    return str(row.id)


def _ensure_skill(db, data: dict, area_id: str) -> None:
    from app.models.skill import Skill

    row = db.query(Skill).filter(Skill.slug == data["slug"]).first()
    if row is None:
        row = Skill(
            slug=data["slug"], name=data["name"], version="v1", status="publicado",
            summary=data["summary"], description=data["description"], flujo=data["flujo"],
            reglas=data["reglas"], done_when=data["done_when"], required_tools=[],
            guardrails=data["guardrails"], history=[], area_id=area_id,
        )
        db.add(row)
    else:
        for f in ("name", "summary", "description", "flujo", "reglas", "done_when", "guardrails"):
            setattr(row, f, data[f])
        row.area_id = area_id
    db.flush()


def _ensure_agent(db, spec: dict, areas: dict, write_slugs: set[str], owner) -> str:
    from app.models.agent import Agent
    from app.services.agent_catalog_service import create_agent, update_agent

    agent = db.query(Agent).filter(Agent.slug == spec["slug_esperado"]).first()
    grants = [{"area_slug": a.slug,
               "access_level": "write" if a.slug in write_slugs else "read"}
              for a in areas.values()]
    payload = {
        "icon": spec["icon"],
        "type": "own",
        "mode": "reactive",
        "mission": spec["mission"],
        "reglas": spec["reglas"],
        "skill_slugs": spec["skill_slugs"],
        "knowledge_grants": grants,
        "enabled": True,
    }
    if spec.get("trigger_config") is not None:
        payload["trigger_config"] = spec["trigger_config"]
    if owner is not None:
        payload["owner_user_id"] = str(owner.id)
    if agent is None:
        agent = create_agent(db, {**payload, "name": spec["name"]}, owner)
        print(f"  + agente «{agent.name}» ({agent.slug})")
    else:
        update_agent(db, agent, payload)
        print(f"  · agente «{agent.name}» actualizado")
    return str(agent.id)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--empresa", required=True, help="slug de la empresa (tenant)")
    ap.add_argument("--responsable", help="email del usuario responsable (bandeja del curador)")
    args = ap.parse_args()

    from app.core.database import SessionLocal
    from app.core.tenancy import system_scope, tenant_scope
    from app.models.tenant import Tenant
    from app.models.user import User
    from app.models.knowledge_area import KnowledgeArea
    from app.services.fuentes_index import _ensure_area

    with system_scope():
        db = SessionLocal()
        try:
            tenant = db.query(Tenant).filter(Tenant.slug == args.empresa).first()
            if tenant is None:
                sys.exit(f"Empresa no encontrada: {args.empresa}")
            owner = None
            with tenant_scope(str(tenant.id)):
                if args.responsable:
                    owner = db.query(User).filter(User.email == args.responsable.lower()).first()
                    if owner is None:
                        sys.exit(f"Usuario no encontrado: {args.responsable}")

                areas = {a.slug: a for a in db.query(KnowledgeArea).all()}
                for slug, name, prefix, desc in AREAS_EXTRA:
                    if slug not in areas:
                        areas[slug] = _ensure_area(db, slug, name, prefix, desc)
                        print(f"  + área {slug} ({prefix})")

                sa_id = _ensure_skill_area(db)
                for s in SKILLS:
                    _ensure_skill(db, s, sa_id)
                    print(f"  · skill {s['slug']}")

                for spec in AGENTES:
                    _ensure_agent(db, spec, areas, set(spec["write_areas"]), owner)
                db.commit()
            print(f"Cerebro listo en «{args.empresa}».")
        finally:
            db.close()


if __name__ == "__main__":
    main()
