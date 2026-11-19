import type { A2uiSurfaceSpec } from '../utils/a2ui';
export interface InboxItem {
  id: string;
  slug: string;
  item_type: string;
  agent_slug?: string | null;
  agent_name?: string | null;
  agent_icon?: string | null;
  icon?: string | null;
  icon_class?: string | null;
  title: string;
  description?: string | null;
  when_label?: string | null;
  correlation_id: string;
  process_status?: string | null;
  resolved: boolean;
  session_id?: string | null;
  run_id?: string | null;
  scope?: Record<string, unknown> | null;
}

export interface InboxCounts {
  total: number;
  proc: number;
  res: number;
  approval?: number;
  input?: number;
}

export interface InboxSummary {
  items: InboxItem[];
  counts: InboxCounts;
}

export interface ConsultableAgent {
  slug: string;
  name: string;
  icon?: string | null;
  mode: string;
  welcome_html: string;
  suggestions: string[];
  executable?: boolean;
}

export interface ChatMessage {
  id: string;
  role: string;
  content_html: string;
  content_blocks?: ContentBlock[];
  trace: string[];
  out_scope: boolean;
  created_at: string;
}

export interface ContentBlock {
  type: string;
  template?: string;
  title?: string;
  accent?: string;
  rows?: { label: string; value: string }[];
  bullets?: string[];
  file_id?: string;
  nombre?: string;
  size_bytes?: number | null;
  content_type?: string | null;
  tool?: string;
  server?: string;
  resource_uri?: string;
  tool_input?: Record<string, unknown>;
  tool_result?: Record<string, unknown> | null;
  surface?: A2uiSurfaceSpec;
}

export interface ChatSessionFile {
  type?: string;
  file_id: string;
  nombre: string;
  size_bytes?: number | null;
  content_type?: string | null;
}

export interface ChatSession {
  id: string;
  correlation_id: string;
  agent_slug: string;
  agent_name: string;
  agent_icon?: string | null;
  agent_sonny?: string | null;
  status: string;
  asset_ctx?: string | null;
  messages: ChatMessage[];
  files?: ChatSessionFile[];
}

export interface ChatUsageBlock {
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  estimated_cost: number;
}

export interface ChatUsage {
  /** Último turno (cero cuando se consulta fuera de un envío). */
  turno: ChatUsageBlock;
  /** Esta sesión (conversación). */
  total: ChatUsageBlock;
  /** Acumulado del agente: todas sus sesiones y ejecuciones. */
  agente?: ChatUsageBlock;
  moneda: string;
}

export interface SendMessageResult {
  user_message: ChatMessage;
  agent_message: ChatMessage;
  session: ChatSession;
  usage?: ChatUsage;
}

export type ChatStreamEvent =
  | { type: 'status'; message: string }
  | { type: 'llm_start'; round: number; message: string }
  | { type: 'tools_planned'; tools: string[]; count: number }
  | { type: 'tool_start'; tool: string; server?: string | null; label: string }
  | { type: 'tool_done'; tool: string; trace?: string | null; ok: boolean }
  | { type: 'user_saved'; user_message: ChatMessage }
  | { type: 'keepalive'; message: string }
  | { type: 'action_pending'; action_id: string; tool: string; risk_level?: string }
  | { type: 'ui_resource'; tool: string; server: string; resource_uri: string; title: string; tool_input: Record<string, unknown> }
  | {
      type: 'done';
      user_message: ChatMessage;
      agent_message: ChatMessage;
      session: ChatSession;
    }
  | { type: 'error'; message: string };

export interface AuditEvent {
  id: string;
  correlation_id: string;
  actor_label: string;
  action: string;
  detail?: string | null;
  result: string;
  time_label: string;
  created_at: string;
}
