"""Resolución de acceso a tools MCP según la configuración del agente."""
from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.mcp_access import (
    MCP_ACCESS_ALL,
    MCP_ACCESS_CUSTOM,
    MCP_ACCESS_FULL,
    MCP_ACCESS_NONE,
    access_allows_tool,
    normalize_access_level,
)
from app.models.agent import Agent, AgentMcpGrant, AgentMcpToolGrant
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool


def normalize_agent_access_level(value: str | None, *, default: str = MCP_ACCESS_NONE) -> str:
    """Normaliza niveles de agente; mapea legacy ``read`` a ``all``."""
    normalized = (value or default).strip().lower()
    if normalized == "read":
        return MCP_ACCESS_ALL
    if normalized in (MCP_ACCESS_NONE, MCP_ACCESS_ALL, MCP_ACCESS_FULL, MCP_ACCESS_CUSTOM):
        return normalized
    return default


@dataclass
class AgentToolAccess:
    access_level_by_server: dict[str, str] = field(default_factory=dict)
    allowed_tool_ids: set[str] = field(default_factory=set)

    def is_tool_allowed(self, tool: McpTool, server: McpServer) -> bool:
        return access_allows_tool(
            self.access_level_by_server.get(server.slug),
            tool.id,
            self.allowed_tool_ids,
            governance=getattr(tool, "governance", ""),
        )


def resolve_agent_tool_access(agent: Agent | None) -> AgentToolAccess:
    if agent is None:
        return AgentToolAccess()

    access_by_server: dict[str, str] = {}
    for grant in agent.mcp_grants or []:
        if grant.mcp_server:
            access_by_server[grant.mcp_server.slug] = normalize_agent_access_level(grant.access_level)

    allowed_tool_ids = {tg.mcp_tool_id for tg in agent.mcp_tool_grants or []}

    return AgentToolAccess(
        access_level_by_server=access_by_server,
        allowed_tool_ids=allowed_tool_ids,
    )


def load_agent_tool_access(db: Session, agent_id: str) -> AgentToolAccess:
    agent = (
        db.query(Agent)
        .options(
            selectinload(Agent.mcp_grants).joinedload(AgentMcpGrant.mcp_server),
            selectinload(Agent.mcp_tool_grants),
        )
        .filter(Agent.id == agent_id)
        .first()
    )
    return resolve_agent_tool_access(agent)
