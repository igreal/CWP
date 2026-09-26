import {
  DashboardOps,
  DashboardSummary,
  DashboardUsageTotals,
} from '../types/platform';

export const EMPTY_DASHBOARD_USAGE: DashboardUsageTotals = {
  llm_calls: 0,
  prompt_tokens: 0,
  completion_tokens: 0,
  cached_tokens: 0,
  estimated_cost: 0,
  currency: 'USD',
  avg_latency_ms: null,
  unpriced_calls: 0,
  unpriced_deployments: [],
};

export const EMPTY_DASHBOARD_OPS: DashboardOps = {
  cycles_open: 0,
  cycles_completed: 0,
  cycles_failed: 0,
  cycles_escalated: 0,
  cycles_aborted: 0,
  approvals_pending: 0,
  approvals_rejected: 0,
  chat_sessions: 0,
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function asNumber(value: unknown, fallback = 0): number {
  return typeof value === 'number' && Number.isFinite(value) ? value : fallback;
}

function asNullableNumber(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

function asString(value: unknown, fallback: string): string {
  return typeof value === 'string' && value.trim() ? value : fallback;
}

function asBoolean(value: unknown, fallback: boolean): boolean {
  return typeof value === 'boolean' ? value : fallback;
}

function normalizeUsage(raw: unknown): DashboardUsageTotals {
  const usage = isRecord(raw) ? raw : {};
  return {
    llm_calls: asNumber(usage.llm_calls),
    prompt_tokens: asNumber(usage.prompt_tokens),
    completion_tokens: asNumber(usage.completion_tokens),
    cached_tokens: asNumber(usage.cached_tokens),
    estimated_cost: asNumber(usage.estimated_cost),
    currency: asString(usage.currency, EMPTY_DASHBOARD_USAGE.currency),
    avg_latency_ms: asNullableNumber(usage.avg_latency_ms),
    unpriced_calls: asNumber(usage.unpriced_calls),
    unpriced_deployments: Array.isArray(usage.unpriced_deployments)
      ? usage.unpriced_deployments.filter((item): item is string => typeof item === 'string')
      : [],
  };
}

function normalizeOps(raw: unknown): DashboardOps {
  const ops = isRecord(raw) ? raw : {};
  return {
    cycles_open: asNumber(ops.cycles_open),
    cycles_completed: asNumber(ops.cycles_completed),
    cycles_failed: asNumber(ops.cycles_failed),
    cycles_escalated: asNumber(ops.cycles_escalated),
    cycles_aborted: asNumber(ops.cycles_aborted),
    approvals_pending: asNumber(ops.approvals_pending),
    approvals_rejected: asNumber(ops.approvals_rejected),
    chat_sessions: asNumber(ops.chat_sessions),
  };
}

/** Evita que un payload incompleto tumbe el Centro de mando al leer `usage.currency`. */
export function normalizeDashboardSummary(raw: unknown): DashboardSummary | null {
  if (!isRecord(raw)) return null;
  return {
    agents_total: asNumber(raw.agents_total),
    agents_enabled: asNumber(raw.agents_enabled),
    mcp_servers: asNumber(raw.mcp_servers),
    mcp_tools: asNumber(raw.mcp_tools),
    skills: asNumber(raw.skills),
    knowledge_areas: asNumber(raw.knowledge_areas),
    period: raw.period === 'month' ? 'month' : 'rolling',
    period_days: asNumber(raw.period_days, 7),
    period_start: typeof raw.period_start === 'string' ? raw.period_start : null,
    include_dry_run: asBoolean(raw.include_dry_run, false),
    usage: normalizeUsage(raw.usage),
    by_agent: Array.isArray(raw.by_agent) ? raw.by_agent : [],
    by_model: Array.isArray(raw.by_model) ? raw.by_model : [],
    ops: normalizeOps(raw.ops),
    daily: Array.isArray(raw.daily) ? raw.daily : [],
  };
}
