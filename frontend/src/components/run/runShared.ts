import { RunDetail, RunFile, RunStep, RunWaitingRequest } from '../../types/runs';
import { isSimulatedRunStep } from '../../utils/formDataRequest';

export const RUN_STATUS_LABEL: Record<
  string,
  { label: string; color: 'default' | 'success' | 'warning' | 'error' | 'info' }
> = {
  running: { label: 'En ejecución', color: 'info' },
  waiting_input: { label: 'Esperando datos', color: 'warning' },
  waiting_approval: { label: 'Esperando aprobación', color: 'warning' },
  sleeping: { label: 'En espera programada', color: 'default' },
  paused: { label: 'Detenido', color: 'warning' },
  pending_close: { label: 'Cierre propuesto', color: 'info' },
  escalated: { label: 'Escalado', color: 'error' },
  failed: { label: 'Fallido', color: 'error' },
  aborted: { label: 'Abortado', color: 'default' },
  completed: { label: 'Completado', color: 'success' },
};

export const STEP_KIND_LABEL: Record<string, string> = {
  llm_turn: 'Nota del agente',
  tool_call: 'Consulta de datos',
  control: 'Decisión de control',
  input: 'Datos aportados',
  approval: 'Aprobación',
  resume: 'Reanudación',
  error: 'Incidencia',
  status: 'Estado',
  hito: 'Hito alcanzado',
  user_message: 'Mensaje de persona',
};

/** Estados en los que una persona puede escribir al ciclo (running exige detener antes). */
export const MESSAGEABLE_STATUSES = [
  'waiting_input',
  'waiting_approval',
  'sleeping',
  'paused',
  'pending_close',
  'escalated',
];

export const ACTIVE_RUN_STATUSES = [
  'running',
  'waiting_input',
  'waiting_approval',
  'sleeping',
  'paused',
  'pending_close',
];

export const FILE_KIND_LABEL: Record<string, string> = {
  aportacion: 'Aportación',
  producto: 'Producto',
  evidencia: 'Evidencia',
};

export function formatDateTime(iso?: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso.endsWith('Z') ? iso : `${iso}Z`);
  return d.toLocaleString('es-ES', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
}

export function formatDayLabel(iso?: string | null): string {
  if (!iso) return 'Sin fecha';
  const d = new Date(iso.endsWith('Z') ? iso : `${iso}Z`);
  return d.toLocaleDateString('es-ES', { weekday: 'long', day: 'numeric', month: 'long' });
}

export function dayKey(iso?: string | null): string {
  if (!iso) return 'unknown';
  const d = new Date(iso.endsWith('Z') ? iso : `${iso}Z`);
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/** Acción en curso: solo el botón pulsado muestra spinner; el resto se deshabilita. */
export type RunBusyAction =
  | 'inputs'
  | 'approve'
  | 'reject'
  | 'resume'
  | 'pause'
  | 'close'
  | 'retry'
  | 'message'
  | 'abort';

export function parsePayload(text: string): unknown {
  const trimmed = text.trim();
  if (!trimmed) return null;
  try {
    return JSON.parse(trimmed);
  } catch {
    return trimmed;
  }
}

export function isActiveRun(status: string): boolean {
  return ACTIVE_RUN_STATUSES.includes(status);
}

export function canMessageRun(status: string): boolean {
  return MESSAGEABLE_STATUSES.includes(status);
}

export type TimelineDayGroup = {
  key: string;
  label: string;
  visible: RunStep[];
  collapsedTools: RunStep[];
};

export function isFailedRunStep(detail?: Record<string, unknown> | null): boolean {
  return detail?.ok === false;
}

export function toolStepError(detail?: Record<string, unknown> | null): string | null {
  return typeof detail?.error === 'string' && detail.error.trim() ? detail.error : null;
}

export function toolStepDurationMs(detail?: Record<string, unknown> | null): number | null {
  return typeof detail?.duration_ms === 'number' ? detail.duration_ms : null;
}

export function toolStepArtifactName(detail?: Record<string, unknown> | null): string | null {
  const artifact = detail?.artifact;
  if (!artifact || typeof artifact !== 'object') return null;
  const nombre = (artifact as { nombre?: unknown }).nombre;
  return typeof nombre === 'string' && nombre.trim() ? nombre : null;
}

const NOTE_TITLE_PREFIX = /^nota:\s*/i;
const HIDDEN_ARG_KEYS = new Set([
  'content_base64',
  '_content_base64',
  'contenido_base64',
  'contenido_texto',
  'contenido',
  'password',
  'token',
  'secret',
  'authorization',
  'api_key',
]);
const ARG_LIST_PREVIEW = 12;
const ARG_STRING_MAX = 160;

export function stepNoteText(step: RunStep): string {
  const text = step.detail && typeof step.detail.text === 'string' ? step.detail.text.trim() : '';
  if (text) return text;
  const title = (step.title ?? '').trim();
  return title.replace(NOTE_TITLE_PREFIX, '').trim();
}

/** Última nota del agente (llm_turn). Es el razonamiento que explica un bloqueo. */
export function latestAgentNote(steps: RunStep[]): string | null {
  for (let i = steps.length - 1; i >= 0; i -= 1) {
    const step = steps[i];
    if (step.kind !== 'llm_turn') continue;
    const note = stepNoteText(step);
    if (note) return note;
  }
  return null;
}

export function isExpandableStep(step: RunStep): boolean {
  return step.kind === 'llm_turn' || step.kind === 'tool_call';
}

export type ToolResultSummary = {
  total?: number;
  idsPedidos?: number;
  sinResultado: string[];
  sinResultadoTotal: number;
  warning?: string;
};

function asFiniteNumber(value: unknown): number | undefined {
  return typeof value === 'number' && Number.isFinite(value) ? value : undefined;
}

export function toolStepResultSummary(detail?: Record<string, unknown> | null): ToolResultSummary {
  const sinRaw = detail?.sin_resultado;
  const sinResultado = Array.isArray(sinRaw)
    ? sinRaw.map((item) => String(item)).filter((item) => item.trim())
    : [];
  const listedTotal = asFiniteNumber(detail?.sin_resultado_total);
  return {
    total: asFiniteNumber(detail?.total),
    idsPedidos: asFiniteNumber(detail?.ids_pedidos),
    sinResultado,
    sinResultadoTotal: listedTotal ?? sinResultado.length,
    warning: typeof detail?.warning === 'string' && detail.warning.trim() ? detail.warning : undefined,
  };
}

export function toolStepArgs(detail?: Record<string, unknown> | null): unknown {
  if (!detail || !('args' in detail)) return undefined;
  const args = detail.args;
  const viaRaw = detail.args_via;
  if (!args || typeof args !== 'object' || Array.isArray(args)) return args;
  if (!viaRaw || typeof viaRaw !== 'object' || Array.isArray(viaRaw)) return args;
  const via = viaRaw as Record<string, unknown>;
  const merged: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(args as Record<string, unknown>)) {
    const mark = via[key];
    if (typeof mark !== 'string') {
      merged[key] = value;
      continue;
    }
    if (value && typeof value === 'object' && !Array.isArray(value)) {
      const obj = value as Record<string, unknown>;
      merged[key] = 'via' in obj ? value : { ...obj, via: mark };
    } else {
      merged[key] = { via: mark, valor: value };
    }
  }
  return merged;
}

function sanitizeArgValue(value: unknown, depth = 0): unknown {
  if (value == null || typeof value === 'number' || typeof value === 'boolean') return value;
  if (typeof value === 'string') {
    return value.length > ARG_STRING_MAX ? `${value.slice(0, ARG_STRING_MAX)}…` : value;
  }
  if (depth >= 3) return '…';
  if (Array.isArray(value)) {
    const preview = value.slice(0, ARG_LIST_PREVIEW).map((item) => sanitizeArgValue(item, depth + 1));
    if (value.length > ARG_LIST_PREVIEW) preview.push(`… +${value.length - ARG_LIST_PREVIEW}`);
    return preview;
  }
  if (typeof value === 'object') {
    const out: Record<string, unknown> = {};
    for (const [key, child] of Object.entries(value as Record<string, unknown>)) {
      if (HIDDEN_ARG_KEYS.has(key.toLowerCase())) continue;
      out[key] = sanitizeArgValue(child, depth + 1);
    }
    return out;
  }
  return String(value);
}

/** JSON corto y sin binarios/PII de canal para pintar al desplegar una tool. */
export function formatToolArgs(args: unknown): string | null {
  if (args == null) return null;
  if (typeof args === 'object' && !Array.isArray(args) && Object.keys(args as object).length === 0) {
    return '{}';
  }
  try {
    return JSON.stringify(sanitizeArgValue(args), null, 2);
  } catch {
    return null;
  }
}

export function formatToolResultLine(summary: ToolResultSummary): string | null {
  const parts: string[] = [];
  if (summary.total != null) parts.push(`${summary.total} fila${summary.total === 1 ? '' : 's'}`);
  if (summary.idsPedidos != null) parts.push(`${summary.idsPedidos} ID${summary.idsPedidos === 1 ? '' : 's'} pedidos`);
  if (summary.sinResultadoTotal > 0) {
    const preview = summary.sinResultado.slice(0, 8).join(', ');
    const extra = summary.sinResultadoTotal > summary.sinResultado.length
      ? ` … +${summary.sinResultadoTotal - summary.sinResultado.length}`
      : summary.sinResultado.length > 8
        ? ` … +${summary.sinResultado.length - 8}`
        : '';
    parts.push(`${summary.sinResultadoTotal} sin resultado${preview ? `: ${preview}${extra}` : ''}`);
  }
  if (summary.warning) parts.push(summary.warning);
  return parts.length > 0 ? parts.join(' · ') : null;
}

/** Tools simuladas y fallidas se quedan visibles; el resto de tool_call se pliega. */
export function isCollapsedToolStep(step: RunStep): boolean {
  return (
    step.kind === 'tool_call' &&
    !isSimulatedRunStep(step.detail) &&
    !isFailedRunStep(step.detail)
  );
}

export function partitionDaySteps(steps: RunStep[]): { visible: RunStep[]; collapsedTools: RunStep[] } {
  return {
    visible: steps.filter((s) => !isCollapsedToolStep(s)),
    collapsedTools: steps.filter(isCollapsedToolStep),
  };
}

export function groupStepsByDayPartitioned(steps: RunStep[]): TimelineDayGroup[] {
  const order: string[] = [];
  const buckets = new Map<string, RunStep[]>();
  for (const step of steps) {
    const key = dayKey(step.created_at);
    if (!buckets.has(key)) {
      buckets.set(key, []);
      order.push(key);
    }
    buckets.get(key)!.push(step);
  }
  return order.map((key) => {
    const daySteps = buckets.get(key) ?? [];
    const { visible, collapsedTools } = partitionDaySteps(daySteps);
    return {
      key,
      label: formatDayLabel(daySteps[0]?.created_at),
      visible,
      collapsedTools,
    };
  });
}

export function summarizeContextValue(value: unknown): string {
  if (value == null) return '—';
  if (typeof value === 'string') return value.length > 80 ? `${value.slice(0, 80)}…` : value;
  if (typeof value === 'number' || typeof value === 'boolean') return String(value);
  if (typeof value === 'object') {
    const rec = value as Record<string, unknown>;
    if (typeof rec.nombre === 'string' && rec.nombre.trim()) return rec.nombre;
    if (typeof rec.filename === 'string' && rec.filename.trim()) return rec.filename;
    if (typeof rec.name === 'string' && rec.name.trim()) return rec.name;
    return 'dato estructurado';
  }
  return 'dato';
}

export type ContextSummary = {
  pending: { key: string; prompt?: string }[];
  contributed: { key: string; summary: string }[];
};

/** Refs de fichero en el contexto del ciclo (no se listan otra vez: viven en artefactos). */
export function isContextFileRef(value: unknown): boolean {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  const rec = value as Record<string, unknown>;
  const hasName = typeof rec.nombre === 'string' || typeof rec.filename === 'string';
  return (
    typeof rec.file_id === 'string' ||
    (hasName &&
      (typeof rec.content_type === 'string' ||
        typeof rec.sha256 === 'string' ||
        typeof rec.size_bytes === 'number'))
  );
}

export function buildContextSummary(run: Pick<RunDetail, 'context' | 'waiting_on'>): ContextSummary {
  const context = run.context ?? {};
  const requests: RunWaitingRequest[] = run.waiting_on?.requests ?? [];
  const pending = requests
    .filter((r) => !(r.key in context))
    .map((r) => ({ key: r.key, prompt: r.prompt }));
  const contributed = Object.keys(context)
    .filter((key) => !isContextFileRef(context[key]))
    .map((key) => ({
      key,
      summary: summarizeContextValue(context[key]),
    }));
  return { pending, contributed };
}

/** Evita pintar el mismo adjunto dos veces (mismo hash) en el expediente. */
export function dedupeRunFiles(files: RunFile[]): RunFile[] {
  const order: string[] = [];
  const byKey = new Map<string, RunFile>();
  for (const file of files) {
    const key = file.sha256?.trim() || file.id;
    const prev = byKey.get(key);
    if (!prev) {
      byKey.set(key, file);
      order.push(key);
      continue;
    }
    if (file.created_at > prev.created_at) byKey.set(key, file);
  }
  return order.map((key) => byKey.get(key)!);
}

export type FileTypeTone = 'excel' | 'pdf' | 'image' | 'text' | 'data' | 'doc' | 'other';

export type FileTypeMeta = {
  ext: string;
  label: string;
  tone: FileTypeTone;
};

export function fileTypeMeta(filename: string, contentType = ''): FileTypeMeta {
  const rawExt = filename.includes('.') ? (filename.split('.').pop() ?? '').toLowerCase() : '';
  const ext = rawExt.replace(/[^a-z0-9]/g, '').slice(0, 5).toUpperCase() || 'FILE';
  const ct = contentType.toLowerCase();
  if (
    ['xlsx', 'xls', 'xlsm'].includes(rawExt) ||
    ct.includes('spreadsheetml') ||
    ct === 'application/vnd.ms-excel'
  ) {
    return { ext: rawExt === 'xls' ? 'XLS' : 'XLSX', label: 'Excel', tone: 'excel' };
  }
  if (rawExt === 'csv' || ct.includes('csv')) return { ext: 'CSV', label: 'CSV', tone: 'data' };
  if (rawExt === 'pdf' || ct.includes('pdf')) return { ext: 'PDF', label: 'PDF', tone: 'pdf' };
  if (['png', 'jpg', 'jpeg', 'gif', 'webp', 'svg'].includes(rawExt) || ct.startsWith('image/')) {
    return { ext: ext.slice(0, 4), label: 'Imagen', tone: 'image' };
  }
  if (rawExt === 'md' || ct.includes('markdown')) return { ext: 'MD', label: 'Markdown', tone: 'text' };
  if (rawExt === 'json' || ct.includes('json')) return { ext: 'JSON', label: 'JSON', tone: 'data' };
  if (['doc', 'docx'].includes(rawExt) || ct.includes('wordprocessingml')) {
    return { ext: rawExt === 'doc' ? 'DOC' : 'DOCX', label: 'Word', tone: 'doc' };
  }
  if (['ppt', 'pptx'].includes(rawExt) || ct.includes('presentationml')) {
    return { ext: rawExt === 'ppt' ? 'PPT' : 'PPTX', label: 'PowerPoint', tone: 'doc' };
  }
  if (['txt', 'log', 'tsv'].includes(rawExt) || (ct.startsWith('text/') && !ct.includes('html'))) {
    return { ext, label: 'Texto', tone: 'text' };
  }
  if (['zip', '7z', 'rar'].includes(rawExt)) return { ext, label: 'Archivo', tone: 'other' };
  return { ext, label: 'Fichero', tone: 'other' };
}

/** Un xlsx real no cabe en menos de ~4 KB. Misma cota para OOXML / OLE / ZIP. */
const MIN_PLAUSIBLE_BYTES: Record<string, number> = {
  xlsx: 4096,
  xlsm: 4096,
  xls: 4096,
  docx: 4096,
  doc: 4096,
  pptx: 4096,
  zip: 4096,
  pdf: 256,
};

export function isImplausibleFileSize(filename: string, sizeBytes: number): boolean {
  if (sizeBytes <= 0) return false;
  const ext = filename.includes('.') ? (filename.split('.').pop() ?? '').toLowerCase() : '';
  const minimum = MIN_PLAUSIBLE_BYTES[ext];
  return minimum != null && sizeBytes < minimum;
}

export function isSuspiciousRunFile(
  file: Pick<RunFile, 'filename' | 'size_bytes'> & { suspicious?: boolean },
): boolean {
  return file.suspicious === true || isImplausibleFileSize(file.filename, file.size_bytes);
}

export function filesByRole(files: RunFile[]): { productos: RunFile[]; otros: RunFile[] } {
  const productos = files.filter((f) => f.kind === 'producto');
  const otros = files.filter((f) => f.kind !== 'producto');
  return { productos, otros };
}

export type FilePreviewKind = 'markdown' | 'csv' | 'spreadsheet' | 'json' | 'text' | 'image' | 'pdf' | 'download';

export function previewKindForFile(filename: string, contentType = ''): FilePreviewKind {
  const ext = filename.split('.').pop()?.toLowerCase() ?? '';
  const ct = contentType.toLowerCase();
  if (['png', 'jpg', 'jpeg', 'gif', 'webp', 'svg'].includes(ext) || ct.startsWith('image/')) return 'image';
  if (ext === 'md' || ct.includes('markdown')) return 'markdown';
  if (ext === 'csv' || ct.includes('csv')) return 'csv';
  if (
    ['xlsx', 'xls'].includes(ext) ||
    ct.includes('spreadsheetml') ||
    ct === 'application/vnd.ms-excel'
  ) {
    return 'spreadsheet';
  }
  if (ext === 'pdf' || ct.includes('pdf')) return 'pdf';
  if (ext === 'json' || ct.includes('json')) return 'json';
  if (['txt', 'log', 'tsv'].includes(ext) || (ct.startsWith('text/') && !ct.includes('html'))) return 'text';
  return 'download';
}

export function parseDelimitedTable(text: string, maxRows = 200): { headers: string[]; rows: string[][] } {
  const lines = text.replace(/^\uFEFF/, '').split(/\r?\n/).filter((l) => l.length > 0);
  if (lines.length === 0) return { headers: [], rows: [] };
  const delimiter = lines[0].includes('\t') ? '\t' : ',';
  const split = (line: string) => {
    if (delimiter === '\t') return line.split('\t');
    const cells: string[] = [];
    let current = '';
    let inQuotes = false;
    for (let i = 0; i < line.length; i += 1) {
      const ch = line[i];
      if (ch === '"') {
        if (inQuotes && line[i + 1] === '"') {
          current += '"';
          i += 1;
        } else {
          inQuotes = !inQuotes;
        }
      } else if (ch === delimiter && !inQuotes) {
        cells.push(current);
        current = '';
      } else {
        current += ch;
      }
    }
    cells.push(current);
    return cells;
  };
  const headers = split(lines[0]);
  const rows = lines.slice(1, maxRows + 1).map(split);
  return { headers, rows };
}
