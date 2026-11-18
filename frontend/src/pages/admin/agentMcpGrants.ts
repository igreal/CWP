import { Agent, McpServer } from '../../types/platform';
import { McpAccessLevel } from '../../types';
import { MCP_ACCESS_LABELS, MCP_ACCESS_LEVELS } from '../../constants/mcpAccess';

export type AgentMcpToolDraft = {
  id: string;
  name: string;
  description?: string | null;
  allowed: boolean;
  governance?: string;
};

export type McpGrantDraft = {
  mcp_server_id: string;
  mcp_slug: string;
  mcp_name: string;
  server_enabled: boolean;
  access_level: McpAccessLevel;
  tools: AgentMcpToolDraft[];
};

export { MCP_ACCESS_LABELS, MCP_ACCESS_LEVELS };

export function normalizeAccessLevel(value: string | undefined): McpAccessLevel {
  const v = (value || 'none').toLowerCase();
  if (v === 'read') return 'all';
  if (v === 'all' || v === 'custom') return v;
  return 'none';
}

export function grantsFromAgent(agent: Agent): McpGrantDraft[] {
  return (agent.mcp_grants ?? []).map((g) => ({
    mcp_server_id: g.mcp_server_id,
    mcp_slug: g.mcp_slug,
    mcp_name: g.mcp_name,
    server_enabled: g.server_enabled,
    access_level: normalizeAccessLevel(g.access_level),
    tools: (g.tools ?? []).map((t) => ({
      id: t.id,
      name: t.name,
      description: t.description,
      allowed: t.allowed,
      governance: t.governance,
    })),
  }));
}

export function grantsFromServers(servers: McpServer[]): McpGrantDraft[] {
  return servers.map((s) => ({
    mcp_server_id: s.slug,
    mcp_slug: s.slug,
    mcp_name: s.name,
    server_enabled: s.status === 'activo' && s.enabled,
    access_level: 'none' as McpAccessLevel,
    tools: (s.tools ?? [])
      .filter((t) => (t.governance || '').toLowerCase() !== 'legacy')
      .map((t) => ({
        id: t.id,
        name: t.name,
        description: t.description,
        allowed: false,
        governance: t.governance,
      })),
  }));
}

/** Enriquece drafts de alta con ids reales de tools desde servidores MCP. */
export function enrichGrantsWithServerTools(
  grants: McpGrantDraft[],
  servers: McpServer[],
): McpGrantDraft[] {
  const bySlug = Object.fromEntries(servers.map((s) => [s.slug, s]));
  return grants.map((g) => {
    const server = bySlug[g.mcp_slug];
    if (!server) return g;
    return {
      ...g,
      mcp_server_id: server.slug,
      tools: (server.tools ?? [])
        .filter((t) => (t.governance || '').toLowerCase() !== 'legacy')
        .map((t) => {
          const prev = g.tools.find((x) => x.id === t.id || x.name === t.name);
          return {
            id: t.id,
            name: t.name,
            description: t.description,
            allowed: prev?.allowed ?? false,
            governance: t.governance,
          };
        }),
    };
  });
}

export function buildMcpPayload(grants: McpGrantDraft[]) {
  return grants.map((g) => ({
    mcp_slug: g.mcp_slug,
    access_level: g.access_level,
    tool_ids:
      g.access_level === 'custom' ? g.tools.filter((t) => t.allowed).map((t) => t.id) : [],
  }));
}

export function setGrantLevel(
  grants: McpGrantDraft[],
  slug: string,
  access_level: McpAccessLevel,
): McpGrantDraft[] {
  return grants.map((g) => {
    if (g.mcp_slug !== slug) return g;
    const firstGrantable = g.tools.findIndex((t) => (t.governance || '').toLowerCase() !== '');
    const tools =
      access_level === 'custom'
        ? g.tools.map((t, idx) => ({ ...t, allowed: idx === firstGrantable && firstGrantable >= 0 }))
        : g.tools.map((t) => ({ ...t, allowed: false }));
    return { ...g, access_level, tools };
  });
}

export function toggleGrantTool(
  grants: McpGrantDraft[],
  slug: string,
  toolId: string,
): McpGrantDraft[] {
  return grants.map((g) => {
    if (g.mcp_slug !== slug) return g;
    return {
      ...g,
      tools: g.tools.map((t) => (t.id === toolId ? { ...t, allowed: !t.allowed } : t)),
    };
  });
}

export function activeMcpCount(grants: McpGrantDraft[]): number {
  return grants.filter(
    (g) =>
      g.access_level !== 'none' &&
      g.server_enabled &&
      (g.access_level === 'all' || g.tools.some((t) => t.allowed)),
  ).length;
}

export function allowedToolsSummary(grant: McpGrantDraft): string {
  if (grant.access_level === 'none') return 'Sin acceso';
  if (grant.access_level === 'all') return 'Todas las de lectura';
  const n = grant.tools.filter((t) => t.allowed).length;
  return `${n}/${grant.tools.length} tools`;
}
