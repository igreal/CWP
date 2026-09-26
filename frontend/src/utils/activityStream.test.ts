import { describe, expect, it } from 'vitest';
import { applyActivityStreamEvent } from './activityStream';

describe('applyActivityStreamEvent', () => {
  it('pasa de spinner a ok en una tool', () => {
    const started = applyActivityStreamEvent([], {
      type: 'tool_start',
      tool: 'excel_escribir',
      label: 'Generando Excel',
    });
    expect(started).toEqual([{ id: 'tool-excel_escribir', label: 'Generando Excel', status: 'running' }]);

    const done = applyActivityStreamEvent(started, { type: 'tool_done', tool: 'excel_escribir', ok: true });
    expect(done[0]?.status).toBe('done');
  });

  it('ignora eventos que no son de actividad', () => {
    const prev = applyActivityStreamEvent([], { type: 'status', message: 'Continuando el ciclo…' });
    expect(applyActivityStreamEvent(prev, { type: 'file_created' })).toBe(prev);
  });
});
