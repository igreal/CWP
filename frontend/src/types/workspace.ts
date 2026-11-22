import type { A2uiSurfaceSpec } from '../utils/a2ui';

export type ArtifactKind = 'markdown' | 'html' | 'sheet' | 'document' | 'presentation';

export interface WorkspaceArtifact {
  id: string;
  session_id: string;
  kind: ArtifactKind;
  title: string;
  version: number;
  created_by: string;
  updated_by: string;
  created_at: string | null;
  updated_at: string | null;
  file_id?: string | null;
  content?: string;
}

export type RiskLevel = 'bajo' | 'medio' | 'alto' | 'critico';

export interface WorkspaceAction {
  id: string;
  session_id: string;
  origin: 'ui' | 'agent';
  server: string;
  tool: string;
  arguments: Record<string, unknown>;
  governance: string;
  risk_level: RiskLevel;
  risk_reasons: string[];
  status: 'pending' | 'executed' | 'failed' | 'rejected';
  result: Record<string, unknown> | null;
  created_at: string | null;
  decided_at: string | null;
}

export interface WorkspaceApp {
  tool: string;
  server: string;
  server_name: string;
  resource_uri: string;
  title: string;
  governance: string;
  requires_args: boolean;
}

export interface UiResource {
  tool: string;
  server: string;
  uri: string;
  mime_type: string;
  html: string;
  csp?: Record<string, string[]> | null;
}

/** Pantalla abierta en el lienzo (MCP Apps). `tool_result` null = la pantalla lo vuelve a pedir. */
export interface OpenApp {
  key: string;
  /** mcp_app (pantalla ui:// del MCP), a2ui (pantalla declarativa del agente) o html (composición viva). */
  kind?: 'mcp_app' | 'a2ui' | 'html';
  html?: string;
  surface?: A2uiSurfaceSpec;
  tool: string;
  server?: string;
  title: string;
  tool_input: Record<string, unknown>;
  tool_result?: Record<string, unknown> | null;
}

export type ToolCallOutcome =
  | { status: 'done'; result: Record<string, unknown> }
  | { status: 'confirmation_required'; action: WorkspaceAction };

export interface CollabTicket {
  room: string;
  token: string;
  url: string;
  expires_in: number;
  user: { name: string; color: string };
}

export interface OfficeConfig {
  enabled: boolean;
  api_url?: string;
  version?: number;
  config?: Record<string, unknown>;
}

export const OFFICE_KINDS = ['document', 'sheet', 'presentation'] as const;
export const OFFICE_EXTENSIONS = /\.(docx?|odt|rtf|xlsx?|ods|csv|pptx?|odp)$/i;

export interface DepartmentApp {
  id: string;
  agent_id: string;
  name: string;
  description: string | null;
  kind: 'mcp_app' | 'a2ui' | 'html';
  spec: { tool?: string; server?: string; tool_input?: Record<string, unknown>; surface?: A2uiSurfaceSpec; html?: string };
  status: 'draft' | 'pending' | 'published' | 'rejected';
  created_by: string;
  approved_by: string | null;
  decided_at: string | null;
  decision_note: string | null;
  created_at: string | null;
  favorite: boolean;
  folder: string | null;
}
