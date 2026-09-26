#!/usr/bin/env python3
"""Sincroniza skills, knowledge y reglas del agente Paco desde paco_platform_config (upsert)."""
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

from scripts.paco_platform_config import AGENT_SLUG, AGENT_UPDATE, KNOWLEDGE, SKILLS


def _upsert_knowledge(db, specs: list[dict]) -> dict[str, KnowledgeDoc]:
    by_slug: dict[str, KnowledgeDoc] = {}
    for k in specs:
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
            doc.history = [{"v": "v1", "date": "04/07", "by": "Kiril", "note": "Sync Paco"}]
        by_slug[k["slug"]] = doc
    db.flush()
    return by_slug


def _link_paco_skill_knowledge(
    db,
    skills: dict[str, Skill],
    knowledge: dict[str, KnowledgeDoc],
    skill_specs: list[dict],
    knowledge_specs: list[dict],
) -> None:
    for s in skill_specs:
        skill = skills[s["slug"]]
        skill.knowledge_docs.clear()
        for kid in s.get("knowledge_slugs", []):
            doc = knowledge.get(kid) or db.query(KnowledgeDoc).filter(KnowledgeDoc.slug == kid).first()
            if doc:
                skill.knowledge_docs.append(doc)

    for k in knowledge_specs:
        doc = knowledge[k["slug"]]
        doc.skills.clear()
        for sid in k.get("skill_slugs", []):
            if sid in skills:
                doc.skills.append(skills[sid])


def _upsert_skills(db, specs: list[dict], knowledge: dict[str, KnowledgeDoc]) -> dict[str, Skill]:
    by_slug: dict[str, Skill] = {}
    for s in specs:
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
        by_slug[s["slug"]] = skill
    db.flush()
    _link_paco_skill_knowledge(db, by_slug, knowledge, specs, KNOWLEDGE)
    return by_slug


def _sync_mcp_grants(db, agent: Agent) -> None:
    grants = AGENT_UPDATE.get("mcp_grants") or {}
    if not grants:
        return
    by_server = {g.mcp_server.slug: g for g in agent.mcp_grants if g.mcp_server}
    for slug, level in grants.items():
        server = db.query(McpServer).filter(McpServer.slug == slug).first()
        if not server:
            continue
        grant = by_server.get(slug)
        if not grant:
            grant = AgentMcpGrant(agent_id=agent.id, mcp_server_id=server.id, access_level=level)
            db.add(grant)
        else:
            grant.access_level = level


def _sync_agent(db, paco_skills: dict[str, Skill], _paco_knowledge: dict[str, KnowledgeDoc]) -> None:
    agent = db.query(Agent).filter(Agent.slug == AGENT_SLUG).first()
    if not agent:
        print(f"Sync Paco: agente [{AGENT_SLUG}] no existe; ejecuta seed_paco_platform.py primero.")
        return

    agent.mission = AGENT_UPDATE["mission"]
    agent.reglas = AGENT_UPDATE["reglas"]
    if AGENT_UPDATE.get("trigger_config"):
        agent.trigger_config = AGENT_UPDATE["trigger_config"]
    if "routing_users" in AGENT_UPDATE:
        agent.routing_users = AGENT_UPDATE["routing_users"]
    script_rc = {**DEFAULT_RESPONSE_CONFIG, **(AGENT_UPDATE.get("response_config") or {})}
    agent.response_config = merge_response_config(agent.response_config, script_rc)

    agent.skills.clear()
    for sid in AGENT_UPDATE["skill_slugs"]:
        skill = paco_skills.get(sid) or db.query(Skill).filter(Skill.slug == sid).first()
        if skill:
            agent.skills.append(skill)

    grant_general_read_if_needed(db, agent, AGENT_UPDATE.get("knowledge_slugs"))

    db.flush()
    _sync_mcp_grants(db, agent)


def main() -> int:
    db = SessionLocal()
    try:
        knowledge = _upsert_knowledge(db, KNOWLEDGE)
        skills = _upsert_skills(db, SKILLS, knowledge)
        _sync_agent(db, skills, knowledge)
        db.commit()
        print(f"Sync Paco: {len(skills)} skills propias, {len(knowledge)} docs, agente [{AGENT_SLUG}] actualizado.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
