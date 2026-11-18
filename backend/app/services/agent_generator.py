"""CWP 6.0 · Generador de agentes a partir de la descripción de un proceso.

El usuario describe un proceso de negocio (texto y, opcionalmente, ficheros con
más contexto) y el LLM propone un plan: agentes nuevos o mejoras de los ya
existentes, capacidades (skills) y conectores MCP que hacen falta. El plan se
revisa y se aplica con ``apply_plan``, que crea skills, agentes y grants con
los servicios del catálogo.
"""
from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy.orm import Session

from app.core.logger import get_logger
from app.models.agent import Agent
from app.models.knowledge_area import KnowledgeArea
from app.models.mcp_server import McpServer
from app.models.skill import Skill
from app.models.user import User
from app.services.agent_catalog_service import create_agent, slugify_name, unique_agent_slug
from app.services.llm.foundry_client import chat_completion
from app.services.platform_catalog_service import create_skill

logger = get_logger(__name__)

MAX_DESCRIPCION = 20000
MAX_FICHEROS = 8
MAX_FICHERO_CHARS = 15000
MAX_PLAN_TOKENS = 4000

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _slug(texto: str) -> str:
    s = _SLUG_RE.sub("-", (texto or "").lower()).strip("-")
    return s[:60] or "generado"


def catalogo(db: Session) -> dict[str, Any]:
    """Lo que el LLM puede reutilizar: agentes, skills, tools y conocimiento."""
    agentes = [
        {
            "slug": a.slug, "nombre": a.name, "mision": (a.mission or "")[:300],
            "skills": [s.slug for s in a.skills],
        }
        for a in db.query(Agent).all()
    ]
    skills = [
        {"slug": s.slug, "nombre": s.name, "resumen": (s.summary or "")[:200]}
        for s in db.query(Skill).all()
    ]
    tools = []
    for srv in db.query(McpServer).all():
        tools.append(
            {
                "conector": srv.slug,
                "tools": [
                    {"slug": t.slug, "nombre": t.name, "gobierno": t.governance or "sin clasificar"}
                    for t in srv.tools or []
                ],
            }
        )
    areas = [
        {"slug": a.slug, "nombre": a.name, "prefijo": a.path_prefix}
        for a in db.query(KnowledgeArea).all()
    ]
    return {"agentes": agentes, "skills": skills, "conectores": tools, "conocimiento": areas}


def _prompt_plan(descripcion: str, cat: dict[str, Any]) -> list[dict[str, str]]:
    sistema = (
        "Eres el arquitecto de digital workers de CWP. A partir de la descripción de un "
        "proceso de negocio, decides qué agentes hacen falta — creando nuevos o reutilizando "
        "y mejorando los existentes — y qué capacidades (skills), tools MCP y conocimiento "
        "necesita cada uno. Responde SOLO con JSON válido con esta forma exacta:\n"
        "{\n"
        '  "resumen": "cómo se cubre el proceso en una frase",\n'
        '  "agentes": [\n'
        "    {\n"
        '      "accion": "crear" | "actualizar" | "reusar",\n'
        '      "slug_existente": "slug si actualizar/reusar (null si crear)",\n'
        '      "nombre": "nombre del agente",\n'
        '      "icono": "emoji corto",\n'
        '      "mision": "misión del agente",\n'
        '      "reglas": ["regla"],\n'
        '      "skills_existentes": ["slug de skill del catálogo"],\n'
        '      "skills_nuevas": [\n'
        "        {\"slug\": \"kebab\", \"nombre\": \"\", \"resumen\": \"\", \"pasos\": [\"\"],\n"
        "         \"done_when\": \"condición de cierre\", \"tools\": [\"slug de tool\"]}\n"
        "      ],\n"
        '      "tools_mcp": [{"conector": "slug", "nivel": "all|custom", "tools": ["slug"]}],\n'
        '      "conocimiento": [{"area": "slug", "nivel": "read|write"}]\n'
        "    }\n"
        "  ],\n"
        '  "notas": "avisos: tools que faltan, conectores por dar de alta, etc."\n'
        "}\n"
        "Reglas: reutiliza agentes y skills existentes siempre que cubran el trabajo; "
        "no inventes slugs de tools o skills que no estén en el catálogo (para tools nuevas "
        "necesarias indícalo en notas); niveles mínimos viables."
    )
    usuario = f"Descripción del proceso de negocio:\n{descripcion}\n\nCatálogo actual:\n{json.dumps(cat, ensure_ascii=False)}"
    return [
        {"role": "system", "content": sistema},
        {"role": "user", "content": usuario},
    ]


def _extraer_json(texto: str) -> dict[str, Any]:
    texto = texto.strip()
    # Tolerante a fences ```json y a texto alrededor.
    m = re.search(r"\{.*\}", texto, re.S)
    if not m:
        raise ValueError("El modelo no devolvió un plan JSON")
    return json.loads(m.group(0))


def generate_plan(db: Session, descripcion: str, ficheros: list[dict[str, str]] | None = None) -> dict[str, Any]:
    """Llama al LLM con la descripción (+ficheros) y el catálogo y devuelve el plan."""
    desc = (descripcion or "").strip()[:MAX_DESCRIPCION]
    if not desc:
        raise ValueError("Describe el proceso de negocio para generar el plan.")
    partes = [desc]
    for f in (ficheros or [])[:MAX_FICHEROS]:
        nombre = str(f.get("nombre") or "fichero")[:120]
        contenido = str(f.get("contenido") or "")[:MAX_FICHERO_CHARS]
        if contenido.strip():
            partes.append(f"\n\n--- Fichero «{nombre}» ---\n{contenido}")
    texto = "\n".join(partes)

    resp = chat_completion(
        _prompt_plan(texto, catalogo(db)),
        temperature=0.3,
        max_tokens=MAX_PLAN_TOKENS,
        task="generacion",
    )
    plan = _extraer_json(resp.choices[0].message.content or "")
    plan.setdefault("agentes", [])
    plan.setdefault("resumen", "")
    plan.setdefault("notas", "")
    return plan


def _crear_skill_nueva(db: Session, user: User, s: dict[str, Any], avisos: list[str]) -> Skill | None:
    slug = _slug(s.get("slug") or s.get("nombre") or "")
    if db.query(Skill).filter(Skill.slug == slug).first():
        avisos.append(f"La skill «{slug}» ya existía: se reutiliza.")
        return db.query(Skill).filter(Skill.slug == slug).first()
    try:
        done_when = s.get("done_when")
        return create_skill(
            db,
            {
                "slug": slug,
                "name": s.get("nombre") or slug,
                "summary": s.get("resumen"),
                "description": s.get("descripcion") or s.get("resumen"),
                "flujo": s.get("pasos") or s.get("flujo") or [],
                "reglas": s.get("reglas") or [],
                "done_when": {"descripcion": done_when} if isinstance(done_when, str) else done_when,
                "required_tools": s.get("tools") or s.get("required_tools") or [],
                "guardrails": s.get("guardrails") or [],
            },
            user,
        )
    except Exception as exc:  # noqa: BLE001 — una skill mala no tira el plan entero
        avisos.append(f"No se pudo crear la skill «{slug}»: {exc}")
        db.rollback()
        return None


def apply_plan(db: Session, user: User, plan: dict[str, Any]) -> dict[str, Any]:
    """Crea/actualiza agentes, skills y grants según el plan aprobado."""
    creados: list[str] = []
    actualizados: list[str] = []
    avisos: list[str] = []

    for spec in plan.get("agentes") or []:
        accion = str(spec.get("accion") or "crear").lower()
        # 1 · skills nuevas primero (los agentes las referencian por slug)
        skill_slugs = [str(s).strip() for s in (spec.get("skills_existentes") or []) if str(s).strip()]
        for s in spec.get("skills_nuevas") or []:
            sk = _crear_skill_nueva(db, user, s, avisos)
            if sk is not None:
                skill_slugs.append(sk.slug)
        # solo slugs existentes
        skill_slugs = [s for s in skill_slugs if db.query(Skill).filter(Skill.slug == s).first()]

        mcp_grants = []
        for g in spec.get("tools_mcp") or []:
            conector = str(g.get("conector") or "").strip()
            if not conector:
                continue
            srv = db.query(McpServer).filter(McpServer.slug == conector).first()
            if srv is None:
                avisos.append(f"Conector «{conector}» no existe: se omite (ver notas del plan).")
                continue
            nivel = str(g.get("nivel") or "all").lower()
            item: dict[str, Any] = {"mcp_slug": conector, "access_level": "all" if nivel == "all" else "custom"}
            if nivel != "all":
                wanted = {str(t).strip() for t in (g.get("tools") or [])}
                ids = [t.id for t in srv.tools or [] if t.slug in wanted or t.name in wanted]
                item["tool_ids"] = ids
                if not ids:
                    avisos.append(f"Sin tools válidas de «{conector}»: se concede en lectura (all).")
                    item = {"mcp_slug": conector, "access_level": "all"}
            mcp_grants.append(item)

        knowledge_grants = []
        for g in spec.get("conocimiento") or []:
            slug = str(g.get("area") or "").strip()
            area = db.query(KnowledgeArea).filter(KnowledgeArea.slug == slug).first() if slug else None
            if area is None:
                avisos.append(f"Área de conocimiento «{slug}» no existe: se omite.")
                continue
            nivel = str(g.get("nivel") or "read").lower()
            knowledge_grants.append({"area_slug": area.slug, "access_level": "write" if nivel == "write" else "read"})

        data = {
            "name": spec.get("nombre") or spec.get("name") or "Agente generado",
            "icon": spec.get("icono"),
            "type": "own",
            "mode": "reactive",
            "mission": spec.get("mision"),
            "reglas": spec.get("reglas") or [],
            "alcance": [spec.get("alcance")] if spec.get("alcance") else [],
            "skill_slugs": skill_slugs,
            "mcp_grants": mcp_grants,
            "knowledge_grants": knowledge_grants,
        }

        try:
            if accion in ("actualizar", "reusar"):
                slug_ex = str(spec.get("slug_existente") or "").strip()
                existente = db.query(Agent).filter(Agent.slug == slug_ex).first() if slug_ex else None
                if existente is None:
                    avisos.append(f"Agente «{slug_ex}» no encontrado: se crea nuevo.")
                    accion = "crear"
                elif accion == "reusar":
                    creados.append(existente.slug)
                    continue
                else:
                    from app.services.agent_catalog_service import update_agent

                    update_agent(db, existente, {k: v for k, v in data.items() if k != "name" or v})
                    actualizados.append(existente.slug)
                    continue
            agente = create_agent(db, data, user)
            creados.append(agente.slug)
        except Exception as exc:  # noqa: BLE001 — un agente malo no tira el resto
            avisos.append(f"No se pudo crear «{data['name']}»: {exc}")
            db.rollback()

    db.commit()
    return {"creados": creados, "actualizados": actualizados, "avisos": avisos}
