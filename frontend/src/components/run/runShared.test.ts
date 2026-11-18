import { describe, expect, it } from 'vitest';
import { RunFile, RunStep } from '../../types/runs';
import {
  buildContextSummary,
  dedupeRunFiles,
  filesByRole,
  fileTypeMeta,
  isImplausibleFileSize,
  isSuspiciousRunFile,
  formatToolArgs,
  formatToolResultLine,
  toolStepArgs,
  groupStepsByDayPartitioned,
  isContextFileRef,
  isExpandableStep,
  isFailedRunStep,
  latestAgentNote,
  parseDelimitedTable,
  partitionDaySteps,
  previewKindForFile,
  stepNoteText,
  summarizeContextValue,
  toolStepResultSummary,
} from './runShared';

function step(partial: Partial<RunStep> & Pick<RunStep, 'seq' | 'kind'>): RunStep {
  return {
    title: partial.title ?? partial.kind,
    detail: partial.detail ?? null,
    created_at: partial.created_at ?? '2026-08-31T10:00:00Z',
    ...partial,
  };
}

describe('partitionDaySteps', () => {
  it('pliega las tool_call reales y deja visibles las simuladas y las fallidas', () => {
    const steps = [
      step({ seq: 1, kind: 'hito', title: 'Perímetro cargado' }),
      step({ seq: 2, kind: 'tool_call', title: 'consultar', detail: { ok: true } }),
      step({ seq: 3, kind: 'tool_call', title: 'depositar', detail: { dry_run: true } }),
      step({
        seq: 4,
        kind: 'tool_call',
        title: 'tool fallida: excel_escribir',
        detail: { ok: false, error: 'hojas_json debe ser una lista JSON' },
      }),
      step({ seq: 5, kind: 'user_message', title: 'mensaje de Rosa' }),
    ];
    const { visible, collapsedTools } = partitionDaySteps(steps);
    expect(visible.map((s) => s.seq)).toEqual([1, 3, 4, 5]);
    expect(collapsedTools.map((s) => s.seq)).toEqual([2]);
  });
});

describe('isFailedRunStep', () => {
  it('solo marca el paso cuando ok es false', () => {
    expect(isFailedRunStep({ ok: false, error: 'fallo' })).toBe(true);
    expect(isFailedRunStep({ ok: true })).toBe(false);
    expect(isFailedRunStep({ tool: 'excel_escribir' })).toBe(false);
    expect(isFailedRunStep(null)).toBe(false);
  });
});

describe('groupStepsByDayPartitioned', () => {
  it('agrupa por día local y no depende del agente', () => {
    const groups = groupStepsByDayPartitioned([
      step({ seq: 1, kind: 'status', created_at: '2026-08-30T08:00:00Z' }),
      step({ seq: 2, kind: 'hito', created_at: '2026-08-31T15:00:00Z' }),
      step({ seq: 3, kind: 'tool_call', created_at: '2026-08-31T16:00:00Z', detail: {} }),
    ]);
    expect(groups).toHaveLength(2);
    expect(groups[1].visible.some((s) => s.seq === 2)).toBe(true);
    expect(groups[1].collapsedTools.some((s) => s.seq === 3)).toBe(true);
  });
});

describe('buildContextSummary', () => {
  it('separa pendiente y aportado, y no repite refs de fichero', () => {
    const summary = buildContextSummary({
      context: {
        fecha_corte: '2026-08-01',
        fichero: { nombre: 'perimetro.xlsx', file_id: 'f1', content_type: 'application/xlsx', size_bytes: 10 },
      },
      waiting_on: {
        type: 'input',
        requests: [
          { key: 'fecha_corte', prompt: 'Fecha de corte', to: [] },
          { key: 'cuenta', prompt: 'Cuenta destino', to: [] },
        ],
      },
    });
    expect(summary.pending.map((p) => p.key)).toEqual(['cuenta']);
    expect(summary.contributed).toEqual([{ key: 'fecha_corte', summary: '2026-08-01' }]);
  });
});

describe('isContextFileRef', () => {
  it('reconoce refs de adjunto y deja pasar texto', () => {
    expect(isContextFileRef({ file_id: 'f1', nombre: 'a.xlsx' })).toBe(true);
    expect(isContextFileRef({ nombre: 'a.xlsx', size_bytes: 12 })).toBe(true);
    expect(isContextFileRef('2026-08-01')).toBe(false);
    expect(isContextFileRef({ a: 1 })).toBe(false);
  });
});

describe('dedupeRunFiles', () => {
  it('deja una entrada por hash y conserva la más reciente', () => {
    const files: RunFile[] = [
      {
        id: 'a',
        filename: 'mismo.xlsx',
        content_type: '',
        size_bytes: 1,
        sha256: 'hash',
        kind: 'aportacion',
        origin: 'persona',
        created_at: '2026-09-01T10:00:00Z',
        downloadable: true,
      },
      {
        id: 'b',
        filename: 'mismo.xlsx',
        content_type: '',
        size_bytes: 1,
        sha256: 'hash',
        kind: 'aportacion',
        origin: 'persona',
        created_at: '2026-09-01T12:00:00Z',
        downloadable: true,
      },
    ];
    expect(dedupeRunFiles(files).map((f) => f.id)).toEqual(['b']);
  });
});

describe('isSuspiciousRunFile', () => {
  it('marca un xlsx de 10 B y respeta el flag del API', () => {
    expect(isImplausibleFileSize('excel_trabajo_vays.xlsx', 10)).toBe(true);
    expect(isImplausibleFileSize('excel_trabajo_vays.xlsx', 4096)).toBe(false);
    expect(isImplausibleFileSize('nota.md', 10)).toBe(false);
    expect(
      isSuspiciousRunFile({
        filename: 'nota.md',
        size_bytes: 80,
        suspicious: true,
      }),
    ).toBe(true);
  });
});

describe('filesByRole', () => {
  it('pone los productos primero sin filtrar por agente', () => {
    const { productos, otros } = filesByRole([
      { id: 'a', filename: 'in.xlsx', content_type: '', size_bytes: 1, sha256: 'a', kind: 'aportacion', origin: 'persona', created_at: '', downloadable: true },
      { id: 'p', filename: 'out.xlsx', content_type: '', size_bytes: 1, sha256: 'p', kind: 'producto', origin: 'agente', created_at: '', downloadable: true },
    ]);
    expect(productos.map((f) => f.id)).toEqual(['p']);
    expect(otros.map((f) => f.id)).toEqual(['a']);
  });
});

describe('previewKindForFile', () => {
  it('abre texto, markdown, Excel y PDF; el resto se descarga', () => {
    expect(previewKindForFile('notas.md', 'text/markdown')).toBe('markdown');
    expect(previewKindForFile('datos.csv', 'text/csv')).toBe('csv');
    expect(previewKindForFile('ctx.json', 'application/json')).toBe('json');
    expect(previewKindForFile('foto.png', 'image/png')).toBe('image');
    expect(previewKindForFile('informe.pdf', 'application/pdf')).toBe('pdf');
    expect(previewKindForFile('tubo.xlsx', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')).toBe(
      'spreadsheet',
    );
    expect(previewKindForFile('legacy.xls', 'application/vnd.ms-excel')).toBe('spreadsheet');
    expect(previewKindForFile('paquete.zip', 'application/zip')).toBe('download');
  });
});

describe('fileTypeMeta', () => {
  it('identifica Excel, PDF e imagen por extensión', () => {
    expect(fileTypeMeta('tubo.xlsx')).toEqual({ ext: 'XLSX', label: 'Excel', tone: 'excel' });
    expect(fileTypeMeta('informe.pdf')).toEqual({ ext: 'PDF', label: 'PDF', tone: 'pdf' });
    expect(fileTypeMeta('foto.png', 'image/png')).toMatchObject({ label: 'Imagen', tone: 'image' });
    expect(fileTypeMeta('notas.docx')).toEqual({ ext: 'DOCX', label: 'Word', tone: 'doc' });
  });
});

describe('parseDelimitedTable', () => {
  it('parsea csv con comillas y tsv', () => {
    const csv = parseDelimitedTable('id,nombre\n1,"foo, bar"\n2,baz');
    expect(csv.headers).toEqual(['id', 'nombre']);
    expect(csv.rows[0]).toEqual(['1', 'foo, bar']);
    const tsv = parseDelimitedTable('a\tb\n1\t2');
    expect(tsv.headers).toEqual(['a', 'b']);
    expect(tsv.rows[0]).toEqual(['1', '2']);
  });
});

describe('latestAgentNote', () => {
  it('usa el texto completo del último llm_turn, no el título recortado', () => {
    const note =
      'Bloqueado en V-03: bucket vacío para todos los IDs del perímetro.\n- La consulta ha devuelto 0 filas.';
    const steps = [
      step({ seq: 1, kind: 'hito', title: 'Perímetro cargado' }),
      step({ seq: 8, kind: 'llm_turn', title: 'nota: borrador', detail: { text: 'borrador' } }),
      step({
        seq: 9,
        kind: 'llm_turn',
        title: `nota: ${note.slice(0, 40)}`,
        detail: { text: note },
      }),
      step({ seq: 10, kind: 'control', title: 'solicitar_datos' }),
    ];
    expect(latestAgentNote(steps)).toBe(note);
  });

  it('si no hay detail.text, quita el prefijo nota: del título', () => {
    expect(latestAgentNote([step({ seq: 1, kind: 'llm_turn', title: 'nota: Falta la fecha' })])).toBe(
      'Falta la fecha',
    );
    expect(latestAgentNote([step({ seq: 1, kind: 'tool_call', title: 'consultar' })])).toBeNull();
  });
});

describe('stepNoteText / isExpandableStep', () => {
  it('prioriza detail.text y marca nota y tool como desplegables', () => {
    expect(stepNoteText(step({ seq: 1, kind: 'llm_turn', title: 'nota: corto', detail: { text: 'largo' } }))).toBe(
      'largo',
    );
    expect(isExpandableStep(step({ seq: 1, kind: 'llm_turn' }))).toBe(true);
    expect(isExpandableStep(step({ seq: 2, kind: 'tool_call' }))).toBe(true);
    expect(isExpandableStep(step({ seq: 3, kind: 'hito' }))).toBe(false);
  });
});

describe('toolStepResultSummary / formatToolArgs', () => {
  it('resume total, sin_resultado y warning sin volcar filas', () => {
    const summary = toolStepResultSummary({
      ok: true,
      total: 0,
      ids_pedidos: 63,
      sin_resultado: ['11', '22', '33'],
      sin_resultado_total: 63,
      warning: 'foto vieja',
    });
    expect(summary.total).toBe(0);
    expect(summary.idsPedidos).toBe(63);
    expect(summary.sinResultadoTotal).toBe(63);
    expect(formatToolResultLine(summary)).toContain('0 filas');
    expect(formatToolResultLine(summary)).toContain('63 IDs pedidos');
    expect(formatToolResultLine(summary)).toContain('63 sin resultado');
    expect(formatToolResultLine(summary)).toContain('foto vieja');
  });

  it('trunca listas largas y oculta binarios', () => {
    const ids = Array.from({ length: 63 }, (_, i) => `id-${i}`);
    const formatted = formatToolArgs({
      ids,
      content_base64: 'UEsA'.repeat(40),
      hoja: 'A',
    });
    expect(formatted).toContain('id-0');
    expect(formatted).toContain('+51');
    expect(formatted).not.toContain('content_base64');
    expect(formatted).not.toContain('UEsA');
  });

  it('marca en el detalle si el argumento llegó por referencia o literal', () => {
    const formatted = formatToolArgs(
      toolStepArgs({
        args: {
          ids: { desde: 'paso:3', columna: 'COL_ID', valores: 63 },
          nombre: 'trabajo.xlsx',
        },
        args_via: { ids: 'referencia', nombre: 'literal' },
      }),
    );
    expect(formatted).toContain('"via": "referencia"');
    expect(formatted).toContain('"via": "literal"');
    expect(formatted).toContain('trabajo.xlsx');
  });
});

describe('summarizeContextValue', () => {
  it('acorta texto y nombra refs de fichero', () => {
    expect(summarizeContextValue({ nombre: 'tubo.xlsx' })).toBe('tubo.xlsx');
    expect(summarizeContextValue('x'.repeat(90)).endsWith('…')).toBe(true);
    expect(summarizeContextValue({ a: 1 })).toBe('dato estructurado');
  });
});
