import { describe, expect, it } from 'vitest';
import {
  fixtureCompleted,
  fixtureRunning,
  fixtureWaitingApproval,
  fixtureWaitingFile,
} from '../../dev/cicloFixtures';
import { buildRunRail, buildRunThread, formatPropuesta } from './runThreadModel';

describe('formatPropuesta', () => {
  it('deja el literal y omite vacío', () => {
    expect(formatPropuesta('día 1')).toBe('día 1');
    expect(formatPropuesta({ fecha: '2026-09-01' })).toContain('2026-09-01');
    expect(formatPropuesta('')).toBeUndefined();
    expect(formatPropuesta(null)).toBeUndefined();
  });
});

describe('buildRunThread', () => {
  it('deja la petición de fichero como tarjeta viva y no inventa la subida', () => {
    const items = buildRunThread(fixtureWaitingFile);
    expect(items.some((item) => item.kind === 'agent_note')).toBe(true);
    expect(items.some((item) => item.kind === 'pending_input')).toBe(true);
    expect(items.some((item) => item.kind === 'human_input')).toBe(false);
  });

  it('enseña el Excel generado como hecho del agente junto a excel_escribir', () => {
    const items = buildRunThread(fixtureWaitingApproval);
    const writer = items.find(
      (item) => item.kind === 'tools' && item.tools.some((tool) => tool.title.includes('excel_escribir')),
    );
    expect(writer?.kind === 'tools').toBe(true);
    const generated = items.find(
      (item) => item.kind === 'agent_file' && item.files.some((file) => file.filename === 'Anexo-1-ensayo.xlsx'),
    );
    expect(generated?.kind === 'agent_file' && generated.title).toContain('ha generado Anexo-1-ensayo.xlsx');
  });

  it('en escalado muestra los productos del agente para descargar', () => {
    const items = buildRunThread({
      ...fixtureCompleted,
      status: 'escalated',
      waiting_on: { type: 'escalated', reason: 'límite de rondas por avance (10) sin tool de control' },
    });
    const failed = items.find((item) => item.kind === 'failed');
    expect(failed?.kind === 'failed' && failed.title).toBe('Ciclo escalado');
    expect(failed?.kind === 'failed' && failed.files?.map((file) => file.filename)).toEqual([
      'Anexo-1-ensayo.xlsx',
      'Acta-cierre-ensayo.md',
    ]);
  });

  it('convierte la subida en un hecho con autor y pliega las tools', () => {
    const items = buildRunThread(fixtureWaitingApproval);
    const upload = items.find((item) => item.kind === 'human_input');
    expect(upload?.kind === 'human_input' && upload.title).toContain('Guillem Peris subió');
    expect(upload?.kind === 'human_input' && upload.files[0]?.filename).toBe('perimetro-septiembre.xlsx');
    const tools = items.filter((item) => item.kind === 'tools');
    expect(tools.length).toBeGreaterThanOrEqual(1);
    expect(items.some((item) => item.kind === 'pending_approval')).toBe(true);
    const approval = items.find((item) => item.kind === 'pending_approval');
    expect(approval?.kind === 'pending_approval' && approval.propuesta).toContain('18 activos');
  });

  it('en vivo enseña tools con spinner y el fichero que acaba de generar el agente', () => {
    const items = buildRunThread(fixtureRunning, {
      activity: [{ id: 'tool-excel_escribir', label: 'Generando Excel', status: 'running' }],
      files: [
        {
          id: 'live-xlsx',
          filename: 'Anexo-vivo.xlsx',
          content_type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
          size_bytes: 12000,
          sha256: 'abc',
          kind: 'producto',
          origin: 'agente',
          created_at: fixtureRunning.updated_at,
          downloadable: true,
        },
      ],
    });
    const working = items.find((item) => item.kind === 'working');
    expect(working?.kind === 'working' && working.activity?.[0]?.label).toBe('Generando Excel');
    const generated = items.find((item) => item.kind === 'agent_file' && item.files[0]?.filename === 'Anexo-vivo.xlsx');
    expect(generated?.kind === 'agent_file' && generated.title).toContain('ha generado Anexo-vivo.xlsx');
  });

  it('con acción en vuelo oculta la aprobación pendiente y muestra el trabajo', () => {
    const items = buildRunThread(fixtureWaitingApproval, { lockWorking: true, activity: [] });
    expect(items.some((item) => item.kind === 'pending_approval')).toBe(false);
    expect(items.some((item) => item.kind === 'working')).toBe(true);
  });

  it('en ejecución muestra razonando con la última tool', () => {
    const items = buildRunThread(fixtureRunning);
    const working = items.find((item) => item.kind === 'working');
    expect(working?.kind === 'working' && working.title).toBe('Razonando…');
    expect(working?.kind === 'working' && working.body).toContain('get_tenant_contract');
    expect(items.some((item) => item.kind === 'human_approval')).toBe(true);
  });

  it('al completar cierra el hilo con resultado', () => {
    const items = buildRunThread(fixtureCompleted);
    const result = items.find((item) => item.kind === 'result');
    expect(result?.kind === 'result' && result.body).toContain('18 activos');
  });
});

describe('buildRunRail', () => {
  it('saca solo hitos y productos del agente', () => {
    const rail = buildRunRail(fixtureCompleted);
    expect(rail.milestones.map((item) => item.title)).toEqual([
      'Perímetro recibido',
      'Anexo 1 aprobado',
      'Acta de cierre generada',
    ]);
    expect(rail.products.map((file) => file.filename)).toEqual([
      'Anexo-1-ensayo.xlsx',
      'Acta-cierre-ensayo.md',
    ]);
    expect(rail.products.every((file) => file.origin === 'agente')).toBe(true);
  });
});
