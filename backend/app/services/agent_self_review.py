"""Automejora de agentes: propuestas de cambio de misión/skills con aprobación humana.

El agente (o el propio sistema tras observar ciclos) propone un cambio sobre sí
mismo — por ejemplo ajustar su misión o aprender una skill. La propuesta llega
al inbox de su responsable como elemento `propuesta_automejora`; solo al
aprobarla se aplica (mission/skills del agente) y queda auditado.
"""
from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.logger import get_logger
from app.models.agent import Agent
from app.models.inbox_item import InboxItem
from app.models.skill import Skill

logger = get_logger(__name__)

ITEM_TYPE = "propuesta_automejora"


def propose_self_improvement(
    db: Session,
    agent: Agent,
    *,
    change: dict[str, Any],
    rationale: str,
    by_user_id: Optional[str] = None,
) -> InboxItem:
    """Crea la propuesta en el inbox del responsable del agente.

    change = {
      "mission": "<nueva misión>",           # opcional — sustituye
      "mission_append": "<texto a añadir>",  # opcional — añade al final
      "skills_add": ["slug", ...],           # opcional — skills nuevas
      "skills_remove": ["slug", ...],        # opcional
    }
    """
    owner = getattr(agent, "owner_user_id", None)
    item = InboxItem(
        slug=f"mejora-{agent.slug}-{uuid.uuid4().hex[:8]}",
        item_type=ITEM_TYPE,
        agent_id=agent.id,
        title=f"{agent.name} propone una mejora",
        description=(rationale or "")[:2000],
        when_label="pendiente de aprobación",
        correlation_id=f"selfreview:{agent.id}",
        routing_users=[str(owner)] if owner else [],
        scope={"propuesta": dict(change), "por": str(by_user_id) if by_user_id else "agente"},
    )
    db.add(item)
    db.flush()
    logger.info("Propuesta de automejora creada",
                extra_data={"agente": agent.slug, "cambio": list(change)})
    return item


def apply_proposal(db: Session, item: InboxItem) -> Agent:
    """Aplica una propuesta aprobada sobre el agente y cierra el elemento."""
    if item.item_type != ITEM_TYPE:
        raise ValueError("No es una propuesta de automejora")
    if item.resolved:
        raise ValueError("La propuesta ya está resuelta")
    agent = db.get(Agent, item.agent_id)
    if agent is None:
        raise ValueError("Agente no encontrado")

    change = ((item.scope or {}).get("propuesta") or {})
    if change.get("mission"):
        agent.mission = str(change["mission"])[:20000]
    if change.get("mission_append"):
        agent.mission = ((agent.mission or "") + "\n\n" + str(change["mission_append"]))[:20000]

    add = [s for s in (change.get("skills_add") or []) if s]
    rem = {s for s in (change.get("skills_remove") or [])}
    if add or rem:
        slugs = {s.slug for s in getattr(agent, "skills", []) or []}
        slugs |= set(add)
        slugs -= rem
        agent.skills = db.query(Skill).filter(Skill.slug.in_(sorted(slugs))).all()

    item.resolved = True
    item.process_status = "aplicada"
    try:
        from app.models.audit_event import AuditEvent

        db.add(AuditEvent(
            kind="agente · automejora aplicada",
            payload={"agente": agent.slug, "cambio": list(change),
                     "item": item.slug},
        ))
    except Exception:  # noqa: BLE001 — la auditoría es opcional aquí
        pass
    db.flush()
    return agent


def reject_proposal(db: Session, item: InboxItem, *, note: Optional[str] = None) -> None:
    if item.item_type != ITEM_TYPE:
        raise ValueError("No es una propuesta de automejora")
    item.resolved = True
    item.process_status = "rechazada"
    if note:
        item.description = ((item.description or "") + f"\n\nRechazada: {note}")[:4000]
    db.flush()
