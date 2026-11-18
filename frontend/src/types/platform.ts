export interface AgentBrief {
  slug: string;
  name: string;
  icon?: string | null;
  type: string;
  mode: string;
  status: string;
  enabled: boolean;
  owner_user_id?: string | null;
  owner?: string | null;
  alcance: string[];
}

export interface AgentMcpToolItem {
  id: string;
  name: string;
  description?: string | null;
  allowed: boolean;
  governance?: string;
}

export interface AgentMcpGrant {
  mcp_server_id: string;
  mcp_slug: string;
  mcp_name: string;
  access_level: string;
  server_enabled: boolean;
  granted: boolean;
  tools: AgentMcpToolItem[];
}

export interface AgentResponseConfig {
  mode?: 'hybrid' | 'structured' | 'prose';
  show_trace_in_html?: boolean;
  presentation_tools?: string[];
  presentation_bindings?: Record<string, string>;
  /** CWP · variante de Sonny (0 = la del slug). */
  sonny_variante?: number;
  /** CWP 6.0 · resolución perezosa: el agente descubre tools con buscar_tools en vez de cargarlas todas. */
  lazy_tools?: boolean;
}

export interface AgentAccessGrant {
  id: string;
  principal_type: 'user' | 'role' | string;
  principal_id: string;
  principal_label: string;
  level: 'use' | 'edit' | string;
}

export interface Agent extends AgentBrief {
  mission?: string | null;
  reglas: string[];
  response_config?: AgentResponseConfig;
  trigger_config?: Record<string, unknown> | null;
  checkpoint_config?: Record<string, unknown> | null;
  routing_users: string[];
  skill_slugs: string[];
  knowledge_grants: AgentKnowledgeGrant[];
  mcp_servers: string[];
  mcp_grants: AgentMcpGrant[];
  llm_deployment?: string | null;
}

export interface AgentCreatePayload {
  name: string;
  icon?: string | null;
  type?: string;
  mode?: string;
  owner_user_id?: string | null;
  alcance?: string[];
  mission?: string;
  reglas?: string[];
  skill_slugs?: string[];
  knowledge_grants?: AgentKnowledgeGrantPayload[];
  mcp_grants?: { mcp_slug: string; access_level: string; tool_ids?: string[] }[];
  response_config?: AgentResponseConfig;
  trigger_config?: Record<string, unknown>;
  checkpoint_config?: Record<string, unknown>;
  llm_deployment?: string | null;
  enabled?: boolean;
}

export interface AgentBundlePatchChange {
  op: string;
  target: string;
  field: string;
  before: unknown;
  after: unknown;
  status: 'changed' | 'unchanged' | string;
}

export interface AgentBundlePatchResult {
  dry_run: boolean;
  applied: boolean;
  target_slug: string;
  changes: AgentBundlePatchChange[];
  errors: string[];
}

export interface AgentUpdatePayload {
  name?: string;
  icon?: string | null;
  owner_user_id?: string | null;
  alcance?: string[];
  mission?: string;
  reglas?: string[];
  enabled?: boolean;
  skill_slugs?: string[];
  knowledge_grants?: AgentKnowledgeGrantPayload[];
  mcp_grants?: { mcp_slug: string; access_level: string; tool_ids?: string[] }[];
  response_config?: AgentResponseConfig;
  trigger_config?: Record<string, unknown>;
  checkpoint_config?: Record<string, unknown>;
  llm_deployment?: string | null;
}

export interface PlatformRuntime {
  mcp_live_enabled: boolean;
  chat_llm_enabled: boolean;
  mcp_tool_cache_enabled: boolean;
  mcp_tool_cache_ttl_seconds: number;
  chat_llm_max_tool_rounds: number;
  chat_llm_max_tools_per_round: number;
  chat_llm_max_tokens: number;
  chat_llm_tool_result_max_chars: number;
  runs_max_rounds_per_advance: number;
  runs_max_rounds_per_advance_min: number;
  runs_max_rounds_per_advance_max: number;
  runs_default_max_turns: number;
  runs_control_reminder_rounds_before_limit: number;
  runs_control_text_only_extra_rounds: number;
  cycle_tool_result_max_chars: number;
  runs_close_grace_hours: number;
  knowledge_read_max_chars: number;
  azure_llm_configured: boolean;
  azure_openai_deployment?: string;
  llm_known_deployments?: string[];
  environment: string;
}

export interface LlmPingResult {
  ok: boolean;
  message?: string;
  error?: string;
}

export interface McpTool {
  id: string;
  slug: string;
  name: string;
  description?: string | null;
  governance: string;
}

export interface McpServer {
  slug: string;
  name: string;
  domain?: string | null;
  accent?: string | null;
  host?: string | null;
  port?: number | null;
  path?: string | null;
  tls: boolean;
  status: string;
  enabled: boolean;
  last_sync?: string | null;
  simulated: boolean;
  tools: McpTool[];
}

export interface McpRuntime {
  live_enabled: boolean;
  default_host: string;
  servers_total: number;
  servers_active: number;
  servers_simulated: number;
  tools_total: number;
  tools_unclassified?: number;
}

export interface McpPingResult {
  ok: boolean;
  server: string;
  url?: string;
  tools?: string[];
  tool_details?: { name: string; description?: string | null }[];
  error?: string;
}

export interface McpServerPayload {
  slug: string;
  name: string;
  domain?: string;
  accent?: string;
  host?: string;
  port?: number;
  path?: string;
  tls?: boolean;
  enabled?: boolean;
  simulated?: boolean;
}

export interface SkillBrief {
  slug: string;
  name: string;
  version: string;
  status: string;
  summary?: string | null;
  updated_at?: string | null;
  area_id?: string | null;
  area_path?: string | null;
  area_name?: string | null;
}

export interface ToolValidation {
  valid: string[];
  orphan: string[];
}

export interface CatalogHistoryEntry {
  version?: string;
  at?: string;
  by?: string;
  action?: string;
  snapshot?: Record<string, unknown>;
}

export interface Skill extends SkillBrief {
  owner_user_id?: string | null;
  owner?: string | null;
  description?: string | null;
  flujo: unknown[];
  reglas: unknown[];
  done_when?: SkillDoneWhen;
  required_tools: unknown[];
  guardrails: string[];
  agent_slugs: string[];
  history: CatalogHistoryEntry[];
  tool_validation?: ToolValidation;
}

export interface SkillDoneWhen {
  product_ext?: string[];
  context_keys?: string[];
}

export const DONE_WHEN_PRODUCT_EXTS = ['.xlsx', '.xls', '.xlsm', '.csv', '.pdf'] as const;

export interface SkillPayload {
  slug?: string;
  name: string;
  owner_user_id?: string | null;
  summary?: string | null;
  description?: string | null;
  flujo?: unknown[];
  reglas?: unknown[];
  done_when?: SkillDoneWhen;
  required_tools?: unknown[];
  guardrails?: string[];
  area_id?: string | null;
  area_path?: string | null;
}

export interface SkillImportPayload {
  skills: Array<SkillPayload & { slug: string }>;
  publish?: boolean;
}

export interface SkillImportResult {
  slug: string;
  action: 'created' | 'updated';
  version: string;
  status: string;
}

export interface SkillArea {
  id: string;
  slug: string;
  name: string;
  path: string;
  description?: string | null;
  parent_id?: string | null;
  sort_order: number;
  skill_count?: number | null;
  child_count?: number | null;
  updated_at?: string | null;
}

export interface SkillAreaPayload {
  slug: string;
  name: string;
  description?: string | null;
  parent_path?: string | null;
  sort_order?: number;
}

export interface SkillTreeEntry {
  kind: 'folder' | 'skill' | string;
  name: string;
  id?: string | null;
  path?: string | null;
  slug?: string | null;
  description?: string | null;
  version?: string | null;
  status?: string | null;
  summary?: string | null;
  skill_count?: number | null;
  child_count?: number | null;
  updated_at?: string | null;
}

export interface SkillTree {
  path: string;
  area: SkillArea;
  entries: SkillTreeEntry[];
}

// --- Base de conocimiento: áreas segmentadas + grafo de ficheros en Blob ---

export type KnowledgeAccessLevel = 'none' | 'read' | 'write';

export interface KnowledgeArea {
  slug: string;
  name: string;
  path_prefix: string;
  description?: string | null;
  my_level?: KnowledgeAccessLevel | null;
  updated_at?: string | null;
  /** CWP 5.0: conocimiento general de la empresa (lo leen todos los departamentos). */
  general?: boolean;
  department_id?: string | null;
}

export interface KnowledgeAreaPayload {
  slug?: string;
  name: string;
  description?: string | null;
  /** CWP 5.0: solo el administrador de la empresa crea conocimiento general. */
  general?: boolean;
}

export interface KnowledgeEntry {
  path: string;
  name: string;
  is_folder: boolean;
  size_bytes?: number | null;
  updated_at?: string | null;
}

export interface KnowledgeTree {
  path: string;
  can_write: boolean;
  entries: KnowledgeEntry[];
}

export interface KnowledgeFile {
  path: string;
  is_text: boolean;
  content?: string | null;
  size_bytes: number;
  can_write: boolean;
}

export interface AgentKnowledgeGrant {
  area_slug: string;
  area_name: string;
  access_level: KnowledgeAccessLevel;
}

export interface AgentKnowledgeGrantPayload {
  area_slug: string;
  access_level: KnowledgeAccessLevel;
}

export interface DashboardUsageTotals {
  llm_calls: number;
  prompt_tokens: number;
  completion_tokens: number;
  cached_tokens: number;
  estimated_cost: number;
  currency: string;
  avg_latency_ms: number | null;
  /** Llamadas sin tarifa en el catálogo: no suman al coste estimado. */
  unpriced_calls: number;
  unpriced_deployments: string[];
}

export interface DashboardAgentUsage {
  agent_id: string | null;
  agent_name: string;
  owner_user_id?: string | null;
  llm_calls: number;
  prompt_tokens: number;
  completion_tokens: number;
  estimated_cost: number;
  cycles_completed: number;
  cycles_failed: number;
  cycles_escalated: number;
  completion_rate: number | null;
  cost_per_completed: number | null;
}

export interface DashboardModelUsage {
  deployment: string;
  llm_calls: number;
  prompt_tokens: number;
  completion_tokens: number;
  estimated_cost: number;
}

export interface DashboardOps {
  cycles_open: number;
  cycles_completed: number;
  cycles_failed: number;
  cycles_escalated: number;
  cycles_aborted: number;
  approvals_pending: number;
  approvals_rejected: number;
  chat_sessions: number;
}

export interface DashboardDailyPoint {
  date: string;
  llm_calls: number;
  estimated_cost: number;
}

export type DashboardPeriodKind = 'rolling' | 'month';

export interface DashboardSummary {
  agents_total: number;
  agents_enabled: number;
  mcp_servers: number;
  mcp_tools: number;
  skills: number;
  knowledge_areas: number;
  /** rolling = últimos N días; month = mes natural en curso (mes natural). */
  period: DashboardPeriodKind;
  period_days: number;
  period_start: string | null;
  include_dry_run: boolean;
  usage: DashboardUsageTotals;
  by_agent: DashboardAgentUsage[];
  by_model: DashboardModelUsage[];
  ops: DashboardOps;
  daily: DashboardDailyPoint[];
}

export interface LlmPriceVersion {
  id: string;
  deployment: string;
  input_per_1m: number;
  output_per_1m: number;
  cached_per_1m: number | null;
  currency: string;
  effective_from: string;
  effective_to: string | null;
  created_at: string;
  active: boolean;
}

export interface LlmPriceVersionPayload {
  deployment: string;
  input_per_1m: number;
  output_per_1m: number;
  cached_per_1m?: number | null;
  currency?: string;
}
