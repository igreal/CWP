"""Agregados del Centro de Mando: uso LLM, coste y operativa de ciclos."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.agent import Agent
from app.models.agent_run import (
    RUN_ACTIVE_STATUSES,
    RUN_STATUS_ABORTED,
    RUN_STATUS_COMPLETED,
    RUN_STATUS_ESCALATED,
    RUN_STATUS_FAILED,
    AgentRun,
    AgentRunApproval,
)
from app.models.conversation import ConversationSession
from app.models.knowledge_area import KnowledgeArea
from app.models.llm_usage import LlmUsageEvent
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool
from app.models.skill import Skill
from app.core.sql_compat import bool_eq
from app.services.llm.llm_usage_service import ensure_default_llm_prices

_ALLOWED_DAYS = {1, 7, 30}
PERIOD_ROLLING = "rolling"
PERIOD_MONTH = "month"


def _as_float(value: Any) -> float:
    if value is None:
        return 0.0
    return float(value)


def _completion_rate(completed: int, failed: int, escalated: int, aborted: int) -> float | None:
    finals = completed + failed + escalated + aborted
    if finals <= 0:
        return None
    return round(completed / finals, 4)


def _usage_query(db: Session, since: datetime, include_dry_run: bool):
    """Query nueva en cada llamada: with_entities/group_by mutan el Query in-place."""
    query = db.query(LlmUsageEvent).filter(LlmUsageEvent.created_at >= since)
    if not include_dry_run:
        query = query.filter(bool_eq(LlmUsageEvent.dry_run, False))
    return query


def _run_query(db: Session, since: datetime, include_dry_run: bool):
    query = db.query(AgentRun).filter(AgentRun.created_at >= since)
    if not include_dry_run:
        query = query.filter(bool_eq(AgentRun.dry_run, False))
    return query


def build_dashboard_summary(
    db: Session,
    *,
    days: int = 7,
    include_dry_run: bool = False,
    period: str = PERIOD_ROLLING,
    now: datetime | None = None,
) -> dict[str, Any]:
    ensure_default_llm_prices(db)
    current = now or datetime.utcnow()
    if period == PERIOD_MONTH:
        # Mes natural en UTC, igual que el análisis de costes de Azure.
        since = current.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        period_days = current.day
    else:
        period = PERIOD_ROLLING
        period_days = days if days in _ALLOWED_DAYS else 7
        since = current - timedelta(days=period_days)

    totals = (
        _usage_query(db, since, include_dry_run)
        .with_entities(
            func.count(LlmUsageEvent.id),
            func.coalesce(func.sum(LlmUsageEvent.prompt_tokens), 0),
            func.coalesce(func.sum(LlmUsageEvent.completion_tokens), 0),
            func.coalesce(func.sum(LlmUsageEvent.cached_tokens), 0),
            func.coalesce(func.sum(LlmUsageEvent.estimated_cost), 0),
            func.avg(LlmUsageEvent.latency_ms),
        )
        .one()
    )

    unpriced_rows = (
        _usage_query(db, since, include_dry_run)
        .filter(LlmUsageEvent.estimated_cost.is_(None))
        .with_entities(LlmUsageEvent.deployment, func.count(LlmUsageEvent.id))
        .group_by(LlmUsageEvent.deployment)
        .all()
    )
    unpriced_calls = sum(int(count) for _, count in unpriced_rows)
    unpriced_deployments = sorted({(dep or "sin-deployment") for dep, _ in unpriced_rows})

    currency_row = (
        _usage_query(db, since, include_dry_run)
        .filter(LlmUsageEvent.currency.isnot(None))
        .with_entities(LlmUsageEvent.currency)
        .first()
    )
    currency = currency_row[0] if currency_row and currency_row[0] else "USD"

    by_agent_usage = (
        _usage_query(db, since, include_dry_run)
        .with_entities(
            LlmUsageEvent.agent_id,
            func.count(LlmUsageEvent.id),
            func.coalesce(func.sum(LlmUsageEvent.prompt_tokens), 0),
            func.coalesce(func.sum(LlmUsageEvent.completion_tokens), 0),
            func.coalesce(func.sum(LlmUsageEvent.estimated_cost), 0),
        )
        .group_by(LlmUsageEvent.agent_id)
        .all()
    )

    run_status_rows = (
        _run_query(db, since, include_dry_run)
        .with_entities(AgentRun.status, func.count(AgentRun.id))
        .group_by(AgentRun.status)
        .all()
    )
    status_counts = {status: int(count) for status, count in run_status_rows}

    agent_run_rows = (
        _run_query(db, since, include_dry_run)
        .with_entities(AgentRun.agent_id, AgentRun.status, func.count(AgentRun.id))
        .group_by(AgentRun.agent_id, AgentRun.status)
        .all()
    )
    agent_ops: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for agent_id, status, count in agent_run_rows:
        if agent_id is None:
            continue
        agent_ops[str(agent_id)][status] = int(count)

    approvals_pending = (
        db.query(func.count(AgentRunApproval.id))
        .filter(AgentRunApproval.status == "pending", AgentRunApproval.created_at >= since)
        .scalar()
        or 0
    )
    approvals_rejected = (
        db.query(func.count(AgentRunApproval.id))
        .filter(
            AgentRunApproval.created_at >= since,
            AgentRunApproval.verdict == "no_ok",
        )
        .scalar()
        or 0
    )
    chat_sessions = (
        db.query(func.count(ConversationSession.id))
        .filter(ConversationSession.created_at >= since)
        .scalar()
        or 0
    )

    daily_source = (
        _usage_query(db, since, include_dry_run)
        .with_entities(
            LlmUsageEvent.created_at,
            LlmUsageEvent.estimated_cost,
        )
        .all()
    )
    daily_acc: dict[str, dict[str, float | int]] = defaultdict(lambda: {"llm_calls": 0, "estimated_cost": 0.0})
    for created_at, cost in daily_source:
        if created_at is None:
            continue
        day = created_at.date().isoformat() if hasattr(created_at, "date") else str(created_at)[:10]
        daily_acc[day]["llm_calls"] = int(daily_acc[day]["llm_calls"]) + 1
        daily_acc[day]["estimated_cost"] = float(daily_acc[day]["estimated_cost"]) + _as_float(cost)
    daily_rows = [(day, data["llm_calls"], data["estimated_cost"]) for day, data in sorted(daily_acc.items())]

    by_model_rows = (
        _usage_query(db, since, include_dry_run)
        .with_entities(
            LlmUsageEvent.deployment,
            func.count(LlmUsageEvent.id),
            func.coalesce(func.sum(LlmUsageEvent.prompt_tokens), 0),
            func.coalesce(func.sum(LlmUsageEvent.completion_tokens), 0),
            func.coalesce(func.sum(LlmUsageEvent.estimated_cost), 0),
        )
        .group_by(LlmUsageEvent.deployment)
        .all()
    )

    agent_ids = {str(row[0]) for row in by_agent_usage if row[0]} | set(agent_ops)
    agents = {
        str(a.id): a
        for a in db.query(Agent).filter(Agent.id.in_(agent_ids)).all()
    } if agent_ids else {}

    by_agent: list[dict[str, Any]] = []
    seen_agents: set[str] = set()
    for agent_id, calls, prompt, completion, cost in by_agent_usage:
        key = str(agent_id) if agent_id else ""
        seen_agents.add(key)
        ops = agent_ops.get(key, {})
        completed = int(ops.get(RUN_STATUS_COMPLETED, 0))
        failed = int(ops.get(RUN_STATUS_FAILED, 0))
        escalated = int(ops.get(RUN_STATUS_ESCALATED, 0))
        aborted = int(ops.get(RUN_STATUS_ABORTED, 0))
        agent = agents.get(key)
        cost_f = _as_float(cost)
        by_agent.append(
            {
                "agent_id": key or None,
                "agent_name": agent.name if agent is not None else "Sin agente",
                "owner_user_id": str(agent.owner_user_id) if agent and agent.owner_user_id else None,
                "llm_calls": int(calls),
                "prompt_tokens": int(prompt),
                "completion_tokens": int(completion),
                "estimated_cost": cost_f,
                "cycles_completed": completed,
                "cycles_failed": failed,
                "cycles_escalated": escalated,
                "completion_rate": _completion_rate(completed, failed, escalated, aborted),
                "cost_per_completed": round(cost_f / completed, 6) if completed else None,
            }
        )
    for key, ops in agent_ops.items():
        if key in seen_agents:
            continue
        completed = int(ops.get(RUN_STATUS_COMPLETED, 0))
        failed = int(ops.get(RUN_STATUS_FAILED, 0))
        escalated = int(ops.get(RUN_STATUS_ESCALATED, 0))
        aborted = int(ops.get(RUN_STATUS_ABORTED, 0))
        agent = agents.get(key)
        by_agent.append(
            {
                "agent_id": key,
                "agent_name": agent.name if agent is not None else "Sin agente",
                "owner_user_id": str(agent.owner_user_id) if agent and agent.owner_user_id else None,
                "llm_calls": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "estimated_cost": 0.0,
                "cycles_completed": completed,
                "cycles_failed": failed,
                "cycles_escalated": escalated,
                "completion_rate": _completion_rate(completed, failed, escalated, aborted),
                "cost_per_completed": None,
            }
        )
    by_agent.sort(key=lambda row: row["estimated_cost"], reverse=True)

    cycles_open = sum(int(status_counts.get(status, 0)) for status in RUN_ACTIVE_STATUSES)

    return {
        "agents_total": db.query(func.count(Agent.id)).scalar() or 0,
        "agents_enabled": db.query(func.count(Agent.id)).filter(bool_eq(Agent.enabled, True)).scalar() or 0,
        "mcp_servers": db.query(func.count(McpServer.id)).scalar() or 0,
        "mcp_tools": db.query(func.count(McpTool.id)).scalar() or 0,
        "skills": db.query(func.count(Skill.id)).scalar() or 0,
        "knowledge_areas": db.query(func.count(KnowledgeArea.id)).scalar() or 0,
        "period": period,
        "period_days": period_days,
        "period_start": since.date().isoformat(),
        "include_dry_run": include_dry_run,
        "usage": {
            "llm_calls": int(totals[0] or 0),
            "prompt_tokens": int(totals[1] or 0),
            "completion_tokens": int(totals[2] or 0),
            "cached_tokens": int(totals[3] or 0),
            "estimated_cost": _as_float(totals[4]),
            "currency": currency,
            "avg_latency_ms": round(_as_float(totals[5]), 1) if totals[5] is not None else None,
            "unpriced_calls": unpriced_calls,
            "unpriced_deployments": unpriced_deployments,
        },
        "by_agent": by_agent,
        "by_model": [
            {
                "deployment": row[0] or "sin-deployment",
                "llm_calls": int(row[1]),
                "prompt_tokens": int(row[2]),
                "completion_tokens": int(row[3]),
                "estimated_cost": _as_float(row[4]),
            }
            for row in sorted(by_model_rows, key=lambda r: _as_float(r[4]), reverse=True)
        ],
        "ops": {
            "cycles_open": cycles_open,
            "cycles_completed": int(status_counts.get(RUN_STATUS_COMPLETED, 0)),
            "cycles_failed": int(status_counts.get(RUN_STATUS_FAILED, 0)),
            "cycles_escalated": int(status_counts.get(RUN_STATUS_ESCALATED, 0)),
            "cycles_aborted": int(status_counts.get(RUN_STATUS_ABORTED, 0)),
            "approvals_pending": int(approvals_pending),
            "approvals_rejected": int(approvals_rejected),
            "chat_sessions": int(chat_sessions),
        },
        "daily": [
            {
                "date": str(row[0]),
                "llm_calls": int(row[1]),
                "estimated_cost": _as_float(row[2]),
            }
            for row in daily_rows
        ],
    }
