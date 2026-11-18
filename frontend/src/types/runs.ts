export interface RunWaitingRequest {
  key: string;
  prompt: string;
  to: string[];
  tipo?: string; // texto | fichero
}

export interface RunWaitingOn {
  type: string; // input | approval | sleep | escalated | paused | pending_close
  requests?: RunWaitingRequest[];
  approval_id?: string;
  key?: string;
  title?: string;
  to?: string[];
  motivo?: string;
  wake_at?: string;
  reason?: string;
  /** Valor que el agente propone ratificar al aprobar, sin payload de la persona. */
  propuesta?: unknown;
  /** pending_close: veredicto del agente y vencimiento del auto-cierre. */
  exito?: boolean;
  auto_close_at?: string;
}

export interface AgentRun {
  id: string;
  agent_slug?: string | null;
  agent_name?: string | null;
  agent_icon?: string | null;
  correlation_id: string;
  status: string;
  waiting_on?: RunWaitingOn | null;
  wake_at?: string | null;
  turns_used: number;
  max_turns: number;
  dry_run?: boolean;
  summary?: string | null;
  result?: Record<string, unknown> | null;
  last_error?: string | null;
  created_at: string;
  updated_at: string;
  finished_at?: string | null;
}

export interface RunStep {
  seq: number;
  kind: string;
  title?: string | null;
  detail?: Record<string, unknown> | null;
  created_at: string;
}

/** Referencia a un fichero del ciclo tal y como entra al contexto del run. */
export interface RunFileRef {
  file_id: string;
  nombre: string;
  content_type: string;
  size_bytes: number;
  sha256: string;
  kind: string;
}

export interface RunApproval {
  id: string;
  key: string;
  title: string;
  context_html?: string | null;
  requested_to: string[];
  status: string; // pending | approved | rejected | cancelled
  verdict?: string | null;
  payload?: unknown;
  attachments?: RunFileRef[] | null;
  decided_at?: string | null;
  created_at: string;
}

export interface RunFile {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  sha256: string;
  kind: string; // aportacion | producto | evidencia
  origin: string; // persona | agente
  source_path?: string | null;
  context_key?: string | null;
  step_seq?: number | null;
  created_at: string;
  purged_at?: string | null;
  downloadable: boolean;
  /** Tamaño no plausible para el tipo (xlsx < 4 KB). El panel lo pinta en rojo. */
  suspicious?: boolean;
  /** Solo en la respuesta de subida: referencia lista para /inputs. */
  ref?: RunFileRef | null;
}

export interface RunDetail extends AgentRun {
  context: Record<string, unknown>;
  steps: RunStep[];
  approvals: RunApproval[];
  files: RunFile[];
}

export type RunStreamEvent =
  | { type: 'status'; message: string }
  | { type: 'llm_start'; round: number; message: string }
  | { type: 'tools_planned'; tools: string[]; count: number }
  | { type: 'tool_start'; tool: string; label: string; server?: string | null }
  | { type: 'tool_done'; tool: string; ok: boolean; title?: string }
  | { type: 'file_created'; file: RunFile; agent_name?: string }
  | { type: 'note'; text: string; agent_name?: string }
  | { type: 'human_event'; kind: string; title: string; body?: string | null; verdict?: string }
  | { type: 'keepalive'; message: string }
  | { type: 'done'; run: RunDetail }
  | { type: 'error'; message: string };
