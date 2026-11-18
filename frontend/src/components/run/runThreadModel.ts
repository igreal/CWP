import { RunDetail, RunFile, RunFileRef, RunStep, RunWaitingRequest } from '../../types/runs';
import { ActivityStep } from '../../utils/activityStream';
import { isSimulatedRunStep } from '../../utils/formDataRequest';
import {
  filesByRole,
  isFailedRunStep,
  stepNoteText,
  toolStepDurationMs,
  toolStepError,
} from './runShared';

export type ThreadActor = 'agent' | 'person' | 'system';

export type ThreadTool = {
  title: string;
  ok: boolean;
  simulated: boolean;
  durationMs: number | null;
};

type ThreadBase = {
  id: string;
  at: string;
};

export type ThreadItem =
  | (ThreadBase & { kind: 'system'; title: string })
  | (ThreadBase & { kind: 'agent_note'; title: string; body: string })
  | (ThreadBase & { kind: 'tools'; title: string; tools: ThreadTool[]; files?: RunFile[] })
  | (ThreadBase & { kind: 'agent_file'; title: string; files: RunFile[] })
  | (ThreadBase & { kind: 'tool_error'; title: string; body?: string })
  | (ThreadBase & { kind: 'human_input'; actorLabel: string; title: string; body?: string; files: RunFile[] })
  | (ThreadBase & {
      kind: 'human_approval';
      actorLabel: string;
      title: string;
      body?: string;
      verdict: 'ok' | 'no_ok';
    })
  | (ThreadBase & { kind: 'human_message'; actorLabel: string; title: string; body?: string; files: RunFile[] })
  | (ThreadBase & { kind: 'pending_input'; title: string; body?: string; requests: RunWaitingRequest[] })
  | (ThreadBase & {
      kind: 'pending_approval';
      title: string;
      body?: string;
      approvalTo: string[];
      contextHtml?: string;
      propuesta?: string;
      files: RunFile[];
    })
  | (ThreadBase & { kind: 'working'; title: string; body?: string; activity?: ActivityStep[] })
  | (ThreadBase & { kind: 'sleeping'; title: string; body?: string; wakeAt?: string })
  | (ThreadBase & { kind: 'pending_close'; title: string; body?: string; autoCloseAt?: string })
  | (ThreadBase & { kind: 'result'; title: string; body?: string })
  | (ThreadBase & { kind: 'failed'; title: string; body?: string; files?: RunFile[] });

export type RunRailModel = {
  milestones: { seq: number; title: string; at: string }[];
  products: RunFile[];
};

export type RunThreadOverlay = {
  activity?: ActivityStep[];
  files?: RunFile[];
  notes?: { text: string; agentName: string }[];
  /** Hay una acción en vuelo: no re-enseñar la tarjeta pendiente si un GET llega tarde. */
  lockWorking?: boolean;
};

function actorLabel(detail?: Record<string, unknown> | null): string {
  const by = detail?.by;
  return typeof by === 'string' && by.trim() ? by.trim() : 'Una persona';
}

function stringList(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value.map((item) => String(item)).filter((item) => item.trim());
}

export function formatPropuesta(value: unknown): string | undefined {
  if (value == null || value === '') return undefined;
  if (typeof value === 'string') {
    const text = value.trim();
    return text || undefined;
  }
  if (typeof value === 'number' || typeof value === 'boolean') return String(value);
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return undefined;
  }
}

export function fileRefAsRunFile(att: RunFileRef): RunFile {
  return {
    id: att.file_id,
    filename: att.nombre,
    content_type: att.content_type,
    size_bytes: att.size_bytes,
    sha256: att.sha256,
    kind: att.kind || 'producto',
    origin: 'agente',
    created_at: '',
    downloadable: true,
  };
}

function filesForKeys(files: RunFile[], keys: string[]): RunFile[] {
  if (keys.length === 0) return [];
  const wanted = new Set(keys);
  return files.filter((file) => file.context_key && wanted.has(file.context_key));
}

function filesForIds(files: RunFile[], ids: string[]): RunFile[] {
  if (ids.length === 0) return [];
  const wanted = new Set(ids);
  return files.filter((file) => wanted.has(file.id));
}

function toTool(step: RunStep): ThreadTool {
  return {
    title: step.title || 'Consulta de datos',
    ok: !isFailedRunStep(step.detail),
    simulated: isSimulatedRunStep(step.detail),
    durationMs: toolStepDurationMs(step.detail),
  };
}

function toolsTitle(tools: ThreadTool[]): string {
  if (tools.length === 1) {
    const prefix = tools[0].simulated ? 'Consultó (simulado)' : 'Consultó';
    return `${prefix} ${tools[0].title}`;
  }
  const simulated = tools.every((tool) => tool.simulated);
  return simulated
    ? `Consultó ${tools.length} fuentes (simulado)`
    : `Consultó ${tools.length} fuentes`;
}

function isWriterStep(step: RunStep): boolean {
  const title = `${step.title || ''} ${typeof step.detail?.tool === 'string' ? step.detail.tool : ''}`;
  return /excel_escribir|guardar_fichero_ciclo|fs_depositar/i.test(title);
}

function filesFromWriterSteps(steps: RunStep[], files: RunFile[], shown: Set<string>): RunFile[] {
  if (!steps.some(isWriterStep)) return [];
  const seqs = new Set(steps.map((step) => step.seq));
  const from = steps.reduce((min, step) => (step.created_at < min ? step.created_at : min), steps[0].created_at);
  const to = steps.reduce((max, step) => (step.created_at > max ? step.created_at : max), steps[0].created_at);
  const out: RunFile[] = [];
  for (const file of files) {
    if (file.kind !== 'producto' || file.origin !== 'agente' || shown.has(file.id)) continue;
    if (file.step_seq != null) {
      if (seqs.has(file.step_seq)) out.push(file);
      continue;
    }
    if (file.created_at && file.created_at >= from && file.created_at <= to) {
      out.push(file);
    }
  }
  return out;
}

function pushTools(
  items: ThreadItem[],
  buffer: RunStep[],
  files: RunFile[],
  shown: Set<string>,
  agentName: string,
) {
  if (buffer.length === 0) return;
  const ok = buffer.filter((step) => !isFailedRunStep(step.detail));
  const failed = buffer.filter((step) => isFailedRunStep(step.detail));
  if (ok.length > 0) {
    const tools = ok.map(toTool);
    const produced = filesFromWriterSteps(ok, files, shown);
    produced.forEach((file) => shown.add(file.id));
    items.push({
      id: `tools-${ok[0].seq}`,
      kind: 'tools',
      at: ok[0].created_at,
      title: toolsTitle(tools),
      tools,
    });
    for (const file of produced) {
      items.push({
        id: `file-${file.id}`,
        kind: 'agent_file',
        at: file.created_at || ok[0].created_at,
        title: `${agentName} ha generado ${file.filename}`,
        files: [file],
      });
    }
  }
  for (const step of failed) {
    items.push({
      id: `tool-error-${step.seq}`,
      kind: 'tool_error',
      at: step.created_at,
      title: step.title || 'Consulta fallida',
      body: toolStepError(step.detail) ?? undefined,
    });
  }
}

function historicalItems(run: RunDetail): ThreadItem[] {
  const items: ThreadItem[] = [];
  const files = run.files ?? [];
  const buffer: RunStep[] = [];
  const shownFiles = new Set<string>();
  const agentName = run.agent_name || 'Agente';

  const flush = () => {
    pushTools(items, buffer, files, shownFiles, agentName);
    buffer.length = 0;
  };

  for (const step of run.steps ?? []) {
    if (step.kind === 'tool_call') {
      buffer.push(step);
      continue;
    }
    flush();

    if (step.kind === 'llm_turn') {
      const body = stepNoteText(step);
      if (!body) continue;
      items.push({
        id: `note-${step.seq}`,
        kind: 'agent_note',
        at: step.created_at,
        title: run.agent_name || 'Agente',
        body,
      });
      continue;
    }

    if (step.kind === 'input') {
      const keys = stringList(step.detail?.keys);
      const matched = filesForKeys(files, keys);
      const label = actorLabel(step.detail);
      items.push({
        id: `input-${step.seq}`,
        kind: 'human_input',
        at: step.created_at,
        actorLabel: label,
        title:
          matched.length === 1
            ? `${label} subió ${matched[0].filename}`
            : matched.length > 1
              ? `${label} subió ${matched.length} ficheros`
              : `${label} aportó ${keys.join(', ') || 'datos'}`,
        body: matched.length === 0 && keys.length > 0 ? keys.join(', ') : undefined,
        files: matched,
      });
      continue;
    }

    if (step.kind === 'approval') {
      const verdict = step.detail?.verdict === 'no_ok' ? 'no_ok' : 'ok';
      const label = actorLabel(step.detail);
      const comment = typeof step.detail?.comment === 'string' ? step.detail.comment : undefined;
      items.push({
        id: `approval-${step.seq}`,
        kind: 'human_approval',
        at: step.created_at,
        actorLabel: label,
        verdict,
        title: verdict === 'ok' ? `${label} aprobó` : `${label} rechazó`,
        body: comment,
      });
      continue;
    }

    if (step.kind === 'user_message') {
      const text = typeof step.detail?.text === 'string' ? step.detail.text : '';
      const fileIds = stringList(step.detail?.files);
      const label = actorLabel(step.detail);
      items.push({
        id: `msg-${step.seq}`,
        kind: 'human_message',
        at: step.created_at,
        actorLabel: label,
        title: text || `${label} escribió al ciclo`,
        body: text || undefined,
        files: filesForIds(files, fileIds),
      });
      continue;
    }

    if (step.kind === 'hito' || step.kind === 'control') continue;

    if (step.kind === 'error') {
      items.push({
        id: `error-${step.seq}`,
        kind: 'failed',
        at: step.created_at,
        title: step.title || 'Incidencia',
        body: typeof step.detail?.error === 'string' ? step.detail.error : undefined,
      });
      continue;
    }

    if (step.kind === 'status' || step.kind === 'resume') {
      items.push({
        id: `sys-${step.seq}`,
        kind: 'system',
        at: step.created_at,
        title: step.title || step.kind,
      });
    }
  }

  flush();
  return items;
}

function workingItem(run: RunDetail, overlay?: RunThreadOverlay): ThreadItem {
  const activity = overlay?.activity ?? [];
  const running = activity.find((step) => step.status === 'running');
  const steps = run.steps ?? [];
  const last = steps.length > 0 ? steps[steps.length - 1] : undefined;
  return {
    id: 'live-working',
    kind: 'working',
    at: run.updated_at,
    title: running?.label || (activity.length > 0 ? 'Trabajando…' : 'Razonando…'),
    body: activity.length > 0 ? undefined : last?.title ? `Utilizando ${last.title}` : undefined,
    activity,
  };
}

function liveItems(run: RunDetail, overlay?: RunThreadOverlay): ThreadItem[] {
  const at = run.updated_at;
  if (overlay?.lockWorking) {
    return [workingItem(run, overlay)];
  }
  if (run.status === 'waiting_input') {
    const requests = run.waiting_on?.requests ?? [];
    return [
      {
        id: 'live-input',
        kind: 'pending_input',
        at,
        title: 'El agente necesita datos para continuar',
        body: latestLiveNote(run),
        requests,
      },
    ];
  }

  if (run.status === 'waiting_approval') {
    const approval = run.approvals.find((item) => item.id === run.waiting_on?.approval_id);
    const attachments = (approval?.attachments ?? []).map(fileRefAsRunFile);
    return [
      {
        id: 'live-approval',
        kind: 'pending_approval',
        at,
        title: run.waiting_on?.title || approval?.title || 'Aprobación pendiente',
        body: latestLiveNote(run),
        approvalTo: run.waiting_on?.to ?? approval?.requested_to ?? [],
        contextHtml: approval?.context_html ?? undefined,
        propuesta: formatPropuesta(run.waiting_on?.propuesta),
        files: attachments,
      },
    ];
  }

  if (run.status === 'running') {
    return [workingItem(run, overlay)];
  }

  if (run.status === 'sleeping') {
    return [
      {
        id: 'live-sleep',
        kind: 'sleeping',
        at,
        title: 'Espera programada',
        body: run.waiting_on?.motivo,
        wakeAt: run.wake_at ?? undefined,
      },
    ];
  }

  if (run.status === 'pending_close') {
    return [
      {
        id: 'live-close',
        kind: 'pending_close',
        at,
        title: 'El agente propone cerrar el ciclo',
        body: run.summary ?? undefined,
        autoCloseAt: run.waiting_on?.auto_close_at ?? run.wake_at ?? undefined,
      },
    ];
  }

  if (run.status === 'completed') {
    return [
      {
        id: 'live-result',
        kind: 'result',
        at: run.finished_at ?? at,
        title: 'Ciclo completado',
        body: run.summary ?? undefined,
      },
    ];
  }

  if (run.status === 'failed' || run.status === 'escalated' || run.status === 'aborted') {
    const products = filesByRole(run.files ?? []).productos.filter((file) => file.origin === 'agente');
    return [
      {
        id: 'live-failed',
        kind: 'failed',
        at,
        title:
          run.status === 'escalated' ? 'Ciclo escalado' : run.status === 'aborted' ? 'Ciclo abortado' : 'Ciclo fallido',
        body: run.waiting_on?.reason ?? run.last_error ?? undefined,
        files: products.length > 0 ? products : undefined,
      },
    ];
  }

  if (run.status === 'paused') {
    return [{ id: 'live-paused', kind: 'system', at, title: 'Ciclo detenido. Puedes escribirle al agente.' }];
  }

  return [];
}

function latestLiveNote(run: RunDetail): string | undefined {
  const steps = run.steps ?? [];
  for (let i = steps.length - 1; i >= 0; i -= 1) {
    if (steps[i].kind !== 'llm_turn') continue;
    const note = stepNoteText(steps[i]);
    if (note) return note;
  }
  return undefined;
}

function overlayItems(run: RunDetail, overlay?: RunThreadOverlay, historical: ThreadItem[] = []): ThreadItem[] {
  if (!overlay) return [];
  const at = run.updated_at;
  const items: ThreadItem[] = [];
  const shown = new Set(
    historical.flatMap((item) => ('files' in item && item.files ? item.files.map((file) => file.id) : [])),
  );
  for (const [index, note] of (overlay.notes ?? []).entries()) {
    items.push({
      id: `live-note-${index}`,
      kind: 'agent_note',
      at,
      title: note.agentName || run.agent_name || 'Agente',
      body: note.text,
    });
  }
  for (const file of overlay.files ?? []) {
    if (shown.has(file.id)) continue;
    items.push({
      id: `live-file-${file.id}`,
      kind: 'agent_file',
      at: file.created_at || at,
      title: `${run.agent_name || 'Agente'} ha generado ${file.filename}`,
      files: [file],
    });
    shown.add(file.id);
  }
  return items;
}

/** Convierte el expediente del ciclo en el hilo cronológico (histórico + parada viva). */
export function buildRunThread(run: RunDetail, overlay?: RunThreadOverlay): ThreadItem[] {
  const historical = historicalItems(run);
  return [...historical, ...overlayItems(run, overlay, historical), ...liveItems(run, overlay)];
}

export function buildRunRail(run: RunDetail, overlay?: RunThreadOverlay): RunRailModel {
  const milestones = (run.steps ?? [])
    .filter((step) => step.kind === 'hito')
    .map((step) => ({
      seq: step.seq,
      title: step.title || 'Hito',
      at: step.created_at,
    }));
  const products = filesByRole(run.files ?? []).productos.filter((file) => file.origin === 'agente');
  for (const file of overlay?.files ?? []) {
    if (file.origin === 'agente' && !products.some((item) => item.id === file.id)) {
      products.push(file);
    }
  }
  return { milestones, products };
}

export function threadNeedsComposer(status: string): boolean {
  return status === 'paused' || status === 'pending_close';
}
