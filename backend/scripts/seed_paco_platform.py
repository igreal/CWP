#!/usr/bin/env python3
"""Alta inicial del agente Paco (adecuación técnica y ubicación). Requiere MCP activos/prinex (seed consulta de activos)."""
from __future__ import annotations

import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from app.core.database import SessionLocal
from app.models.agent import Agent, AgentMcpGrant
from app.models.knowledge_doc import KnowledgeDoc
from app.models.mcp_server import McpServer
from app.models.skill import Skill
from app.services.knowledge_area_service import grant_general_read_if_needed
from app.services.presentation_config import DEFAULT_RESPONSE_CONFIG, merge_response_config

from scripts.paco_platform_config import (
    AGENT,
    AGENT_SLUG,
    AGENT_UPDATE,
    KNOWLEDGE,
    SHARED_KNOWLEDGE_SLUGS,
    SHARED_SKILL_SLUGS,
    SKILLS,
)


def _upsert_paco_knowledge(db) -> dict[str, KnowledgeDoc]:
    by_slug: dict[str, KnowledgeDoc] = {}
    for k in KNOWLEDGE:
        doc = db.query(KnowledgeDoc).filter(KnowledgeDoc.slug == k["slug"]).first()
        if not doc:
            doc = KnowledgeDoc(slug=k["slug"])
            db.add(doc)
        doc.name = k["name"]
        doc.type = k["type"]
        doc.version = "v1"
        doc.status = "publicado"
        doc.updated_label = "04/07"
        doc.updated_by = k.get("updated_by")
        doc.summary = k.get("summary")
        doc.when_use = k.get("when_use", [])
        doc.not_for = k.get("not_for", [])
        doc.excerpt = k.get("excerpt")
        doc.editable = k.get("editable")
        if not doc.history:
            doc.history = [{"v": "v1", "date": "04/07", "by": "Kiril", "note": "Alta Paco"}]
        by_slug[k["slug"]] = doc
    db.flush()
    return by_slug


def _upsert_paco_skills(db, knowledge: dict[str, KnowledgeDoc]) -> dict[str, Skill]:
    by_slug: dict[str, Skill] = {}
    for s in SKILLS:
        skill = db.query(Skill).filter(Skill.slug == s["slug"]).first()
        if not skill:
            skill = Skill(slug=s["slug"])
            db.add(skill)
        skill.name = s["name"]
        skill.version = "v1"
        skill.status = "prototipo"
        skill.owner = "Plataforma Kiril"
        skill.summary = s.get("summary")
        skill.description = s.get("description")
        skill.flujo = s.get("flujo", [])
        skill.reglas = s.get("reglas", [])
        skill.required_tools = s.get("required_tools", [])
        skill.guardrails = s.get("guardrails", [])
        skill.knowledge_docs.clear()
        for kid in s.get("knowledge_slugs", []):
            doc = knowledge.get(kid) or db.query(KnowledgeDoc).filter(KnowledgeDoc.slug == kid).first()
            if doc:
                skill.knowledge_docs.append(doc)
        by_slug[s["slug"]] = skill
    db.flush()

    for k in KNOWLEDGE:
        doc = knowledge[k["slug"]]
        doc.skills.clear()
        for sid in k.get("skill_slugs", []):
            if sid in by_slug:
                doc.skills.append(by_slug[sid])
    db.flush()
    return by_slug


def _resolve_skills(db, paco_skills: dict[str, Skill]) -> list[Skill]:
    resolved: list[Skill] = []
    seen: set[str] = set()
    for slug in AGENT_UPDATE["skill_slugs"]:
        if slug in seen:
            continue
        skill = paco_skills.get(slug) or db.query(Skill).filter(Skill.slug == slug).first()
        if not skill:
            missing = slug
            if slug in SHARED_SKILL_SLUGS:
                raise RuntimeError(
                    f"Skill compartida [{missing}] no encontrada. Ejecuta seed_consulta_activos.py y sync_consulta_activos.py primero."
                )
            raise RuntimeError(f"Skill [{missing}] no encontrada.")
        seen.add(slug)
        resolved.append(skill)
    return resolved


def _resolve_knowledge(db, paco_knowledge: dict[str, KnowledgeDoc]) -> list[KnowledgeDoc]:
    resolved: list[KnowledgeDoc] = []
    seen: set[str] = set()
    for slug in AGENT_UPDATE["knowledge_slugs"]:
        if slug in seen:
            continue
        doc = paco_knowledge.get(slug) or db.query(KnowledgeDoc).filter(KnowledgeDoc.slug == slug).first()
        if not doc:
            if slug in SHARED_KNOWLEDGE_SLUGS:
                raise RuntimeError(
                    f"Knowledge compartido [{slug}] no encontrado. Ejecuta seed_consulta_activos.py y sync_consulta_activos.py primero."
                )
            raise RuntimeError(f"Knowledge [{slug}] no encontrado.")
        seen.add(slug)
        resolved.append(doc)
    return resolved


def main() -> int:
    db = SessionLocal()
    try:
        if db.query(Agent).filter(Agent.slug == AGENT_SLUG).first():
            print(f"Seed Paco: ya existe [{AGENT_SLUG}], omitiendo. Usa sync_paco_platform.py para actualizar.")
            return 0

        required_mcp = list((AGENT_UPDATE.get("mcp_grants") or {}).keys())
        for mslug in required_mcp:
            if not db.query(McpServer).filter(McpServer.slug == mslug).first():
                print(f"Seed Paco: MCP [{mslug}] no encontrado. Ejecuta seed_consulta_activos.py primero.")
                return 1

        paco_knowledge = _upsert_paco_knowledge(db)
        paco_skills = _upsert_paco_skills(db, paco_knowledge)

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
            mission=AGENT_UPDATE["mission"],
            reglas=AGENT_UPDATE["reglas"],
            trigger_config=AGENT_UPDATE.get("trigger_config"),
            checkpoint_config=AGENT.get("checkpoint_config"),
            routing_users=AGENT.get("routing_users", []),
            response_config=merge_response_config(
                None,
                {**DEFAULT_RESPONSE_CONFIG, **(AGENT_UPDATE.get("response_config") or {})},
            ),
        )
        for skill in _resolve_skills(db, paco_skills):
            agent.skills.append(skill)
        _resolve_knowledge(db, paco_knowledge)

        for mslug, level in (AGENT_UPDATE.get("mcp_grants") or {}).items():
            server = db.query(McpServer).filter(McpServer.slug == mslug).first()
            if server:
                agent.mcp_grants.append(AgentMcpGrant(mcp_server_id=server.id, access_level=level))

        db.add(agent)
        db.flush()
        grant_general_read_if_needed(db, agent, AGENT_UPDATE.get("knowledge_slugs"))
        db.commit()
        print(
            f"Seed Paco: agente [{AGENT_SLUG}] creado · "
            f"{len(agent.skills)} skills · grant de conocimiento · "
            f"MCP: {', '.join(required_mcp)}."
        )
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
