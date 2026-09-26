import { RunDetail, RunFile, RunStep } from '../types/runs';

const RUN_ID = 'dev-ciclo-ensayo';
const ACTOR = 'Guillem Peris';
const AGENT = {
  slug: 'ciclo_ensayo',
  name: 'Ciclo de ensayo',
  icon: '🔁',
};

function step(seq: number, kind: string, title: string, at: string, detail: Record<string, unknown> | null = null): RunStep {
  return { seq, kind, title, detail, created_at: at };
}

function file(partial: Omit<RunFile, 'downloadable'> & { downloadable?: boolean }): RunFile {
  return { downloadable: true, ...partial };
}

function baseRun(partial: Partial<RunDetail> & Pick<RunDetail, 'status' | 'updated_at'>): RunDetail {
  return {
    id: RUN_ID,
    agent_slug: AGENT.slug,
    agent_name: AGENT.name,
    agent_icon: AGENT.icon,
    correlation_id: 'KRL-DEV-CICLO-001',
    waiting_on: null,
    wake_at: null,
    turns_used: 2,
    max_turns: 24,
    dry_run: true,
    summary: null,
    result: null,
    last_error: null,
    created_at: '2026-09-10T09:02:00Z',
    finished_at: null,
    context: {},
    steps: [],
    approvals: [],
    files: [],
    ...partial,
  };
}

const launched = step(1, 'status', 'ciclo lanzado (modo prueba)', '2026-09-10T09:02:00Z', {
  dry_run: true,
  initial_keys: [],
});

const notePidePerimetro = step(
  2,
  'llm_turn',
  'nota: Necesito el Excel de perímetro para contrastar cartera.',
  '2026-09-10T09:02:12Z',
  {
    text: [
      '**Qué necesito**',
      '- El **Excel de perímetro** para contrastar cartera Prinex.',
      '- Con eso te propondré el anexo.',
      '',
      '*Fuente: arranque del ciclo*',
    ].join('\n'),
  },
);

const pidePerimetro = step(3, 'control', 'solicitar_datos: perimetro', '2026-09-10T09:02:13Z', {
  key: 'perimetro',
});

export const fixtureWaitingFile: RunDetail = baseRun({
  status: 'waiting_input',
  turns_used: 1,
  updated_at: '2026-09-10T09:02:13Z',
  waiting_on: {
    type: 'input',
    requests: [
      {
        key: 'perimetro',
        prompt: 'Adjunta el Excel de perímetro (activos del ciclo).',
        to: ['guillem'],
        tipo: 'fichero',
      },
    ],
  },
  steps: [launched, notePidePerimetro, pidePerimetro],
});

const perimetroFile = file({
  id: 'file-perimetro',
  filename: 'perimetro-septiembre.xlsx',
  content_type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  size_bytes: 48200,
  sha256: 'abc123perimetro',
  kind: 'aportacion',
  origin: 'persona',
  context_key: 'perimetro',
  created_at: '2026-09-10T09:08:40Z',
});

const inputPerimetro = step(4, 'input', 'datos aportados: perimetro', '2026-09-10T09:08:40Z', {
  keys: ['perimetro'],
  by: ACTOR,
});

const hitoPerimetro = step(5, 'hito', 'Perímetro recibido', '2026-09-10T09:08:41Z');

const toolsCartera = step(6, 'tool_call', 'get_cartera_activo', '2026-09-10T09:08:55Z', {
  ok: true,
  duration_ms: 420,
  total: 18,
});

const toolsEstados = step(7, 'tool_call', 'list_estados_activo', '2026-09-10T09:09:01Z', {
  ok: true,
  duration_ms: 210,
  total: 18,
});

const anexoFile = file({
  id: 'file-anexo',
  filename: 'Anexo-1-ensayo.xlsx',
  content_type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  size_bytes: 61200,
  sha256: 'abc123anexo',
  kind: 'producto',
  origin: 'agente',
  step_seq: 8,
  created_at: '2026-09-10T09:09:40Z',
});

const toolAnexo = step(8, 'tool_call', 'excel_escribir', '2026-09-10T09:09:38Z', {
  ok: true,
  duration_ms: 880,
  artifact: { nombre: 'Anexo-1-ensayo.xlsx' },
});

const noteAprueba = step(
  9,
  'llm_turn',
  'nota: Anexo listo para revisión.',
  '2026-09-10T09:09:50Z',
  {
    text: [
      '**Qué ha pasado**',
      '- He contrastado los 18 activos del **Excel de perímetro** con cartera Prinex.',
      '- El anexo resume altas, bajas y estados.',
      '**Estado**',
      '- `activos_ok`: 18',
      '- `sin_estado`: 2',
      '',
      '*Fuente: excel_escribir*',
    ].join('\n'),
  },
);

const pideAprobacion = step(10, 'control', 'solicitar_aprobacion: anexo1', '2026-09-10T09:09:51Z');

const approvalId = 'appr-anexo-1';

export const fixtureWaitingApproval: RunDetail = baseRun({
  status: 'waiting_approval',
  turns_used: 3,
  updated_at: '2026-09-10T09:09:51Z',
  context: { perimetro: { file_id: perimetroFile.id, nombre: perimetroFile.filename } },
  waiting_on: {
    type: 'approval',
    approval_id: approvalId,
    key: 'anexo1',
    title: 'Anexo 1 · perímetro contrastado',
    to: ['guillem'],
    propuesta: 'Anexo 1 válido: 18 activos, 2 sin estado en Prinex',
  },
  steps: [
    launched,
    notePidePerimetro,
    pidePerimetro,
    inputPerimetro,
    hitoPerimetro,
    toolsCartera,
    toolsEstados,
    toolAnexo,
    noteAprueba,
    pideAprobacion,
  ],
  files: [perimetroFile, anexoFile],
  approvals: [
    {
      id: approvalId,
      key: 'anexo1',
      title: 'Anexo 1 · perímetro contrastado',
      context_html: '18 activos contrastados. 2 sin estado en Prinex. El resto cuadra con cartera.',
      requested_to: ['guillem'],
      status: 'pending',
      attachments: [
        {
          file_id: anexoFile.id,
          nombre: anexoFile.filename,
          content_type: anexoFile.content_type,
          size_bytes: anexoFile.size_bytes,
          sha256: anexoFile.sha256,
          kind: 'producto',
        },
      ],
      created_at: '2026-09-10T09:09:51Z',
    },
  ],
});

export const fixtureRunning: RunDetail = baseRun({
  status: 'running',
  turns_used: 4,
  updated_at: '2026-09-10T09:12:10Z',
  context: fixtureWaitingApproval.context,
  steps: [
    ...fixtureWaitingApproval.steps,
    step(11, 'approval', 'aprobación aceptada: anexo1', '2026-09-10T09:11:20Z', {
      verdict: 'ok',
      by: ACTOR,
      comment: 'OK, seguid con el cierre.',
    }),
    step(12, 'hito', 'Anexo 1 aprobado', '2026-09-10T09:11:21Z'),
    step(13, 'tool_call', 'get_tenant_contract', '2026-09-10T09:12:08Z', {
      ok: true,
      duration_ms: 310,
    }),
  ],
  files: fixtureWaitingApproval.files,
  approvals: [
    {
      ...fixtureWaitingApproval.approvals[0],
      status: 'approved',
      verdict: 'ok',
      decided_at: '2026-09-10T09:11:20Z',
    },
  ],
});

const cierreFile = file({
  id: 'file-cierre',
  filename: 'Acta-cierre-ensayo.md',
  content_type: 'text/markdown',
  size_bytes: 4200,
  sha256: 'abc123cierre',
  kind: 'producto',
  origin: 'agente',
  created_at: '2026-09-10T09:14:02Z',
});

export const fixtureCompleted: RunDetail = baseRun({
  status: 'completed',
  turns_used: 6,
  updated_at: '2026-09-10T09:14:20Z',
  finished_at: '2026-09-10T09:14:20Z',
  summary: 'Perímetro contrastado, Anexo 1 aprobado y acta de cierre generada. 18 activos, 2 pendientes de estado en Prinex.',
  context: fixtureWaitingApproval.context,
  steps: [
    ...fixtureRunning.steps,
    step(
      14,
      'llm_turn',
      'nota: Ciclo listo para cerrar.',
      '2026-09-10T09:14:10Z',
      { text: 'Dejo el acta de cierre con el resumen del contraste y los dos códigos sin estado. El ciclo puede cerrarse.' },
    ),
    step(15, 'hito', 'Acta de cierre generada', '2026-09-10T09:14:12Z'),
  ],
  files: [...fixtureWaitingApproval.files, cierreFile],
  approvals: fixtureRunning.approvals,
});

export const CICLO_FIXTURES: { id: string; label: string; hint: string; run: RunDetail }[] = [
  {
    id: 'waiting_file',
    label: 'Pide fichero',
    hint: 'Tarjeta viva de adjunto. Al enviar, la línea pasa a «Guillem Peris subió…».',
    run: fixtureWaitingFile,
  },
  {
    id: 'waiting_approval',
    label: 'Pide aprobación',
    hint: 'Ya se ve el fichero subido y la parada de aprobación.',
    run: fixtureWaitingApproval,
  },
  {
    id: 'running',
    label: 'Agente trabajando',
    hint: 'Razonando / utilizando la última tool.',
    run: fixtureRunning,
  },
  {
    id: 'completed',
    label: 'Completado',
    hint: 'Hilo cerrado con productos del agente en el rail.',
    run: fixtureCompleted,
  },
];

function nextSeq(run: RunDetail): number {
  const last = run.steps.length > 0 ? run.steps[run.steps.length - 1] : undefined;
  return (last?.seq ?? 0) + 1;
}

function nowIso(): string {
  return new Date().toISOString();
}

/** Simula en local «enviar datos / fichero» para iterar el hilo sin API. */
export function applyPlaygroundInput(
  run: RunDetail,
  actorLabel: string,
  textValues: Record<string, unknown>,
  uploaded: RunFile[],
): RunDetail {
  const requests = run.waiting_on?.requests ?? [];
  const keys = [...Object.keys(textValues), ...uploaded.map((file) => file.context_key || '').filter(Boolean)];
  const at = nowIso();
  const seq = nextSeq(run);
  const inputStep = step(seq, 'input', `datos aportados: ${keys.join(', ')}`, at, { keys, by: actorLabel });
  const remaining = requests.filter((req) => !keys.includes(req.key));
  const context = { ...run.context, ...textValues };
  for (const item of uploaded) {
    if (item.context_key) {
      context[item.context_key] = { file_id: item.id, nombre: item.filename };
    }
  }

  if (remaining.length > 0) {
    return {
      ...run,
      context,
      files: [...run.files, ...uploaded],
      steps: [...run.steps, inputStep],
      waiting_on: { ...run.waiting_on, type: 'input', requests: remaining },
      updated_at: at,
    };
  }

  return {
    ...fixtureWaitingApproval,
    id: run.id,
    dry_run: run.dry_run,
    context,
    files: [...run.files, ...uploaded, ...fixtureWaitingApproval.files.filter((file) => file.origin === 'agente')],
    steps: [...run.steps, inputStep, hitoPerimetro, toolsCartera, toolsEstados, toolAnexo, noteAprueba, pideAprobacion],
    updated_at: at,
  };
}

/** Simula en local aprobar / rechazar. */
export function applyPlaygroundApproval(
  run: RunDetail,
  actorLabel: string,
  verdict: 'ok' | 'no_ok',
  comment?: string,
): RunDetail {
  const at = nowIso();
  const seq = nextSeq(run);
  const approvalStep = step(
    seq,
    'approval',
    verdict === 'ok' ? 'aprobación aceptada: anexo1' : 'aprobación rechazada: anexo1',
    at,
    { verdict, by: actorLabel, comment },
  );

  if (verdict === 'no_ok') {
    return {
      ...run,
      status: 'escalated',
      waiting_on: { type: 'escalated', reason: `aprobación «anexo1» rechazada por ${actorLabel}` },
      steps: [...run.steps, approvalStep],
      updated_at: at,
    };
  }

  return {
    ...fixtureCompleted,
    id: run.id,
    dry_run: run.dry_run,
    steps: [...run.steps, approvalStep, step(seq + 1, 'hito', 'Anexo 1 aprobado', at)],
    updated_at: at,
    finished_at: at,
  };
}

export function playgroundFileFromBrowser(key: string, chosen: File): RunFile {
  return file({
    id: `local-${key}-${chosen.name}`,
    filename: chosen.name,
    content_type: chosen.type || 'application/octet-stream',
    size_bytes: chosen.size,
    sha256: `local-${chosen.name}`,
    kind: 'aportacion',
    origin: 'persona',
    context_key: key,
    created_at: nowIso(),
  });
}
