import { describe, expect, it } from 'vitest';
import { layoutProcess, wrapText } from './SwimlaneDiagram';
import type { ProcessStepOut } from '../../types/org';

function step(key: string, lane: string | null, kind: ProcessStepOut['kind'] = 'tarea'): ProcessStepOut {
  return {
    key,
    name: key,
    kind,
    lane_key: lane,
    dara: null,
    current_level: 0,
    target_level: 0,
    agent_id: null,
    tools: [],
    next: [],
    agent: null,
    agent_from_lane: false,
    eval: null,
  };
}

describe('layoutProcess', () => {
  const lanes = [
    { key: 'a', name: 'A', kind: 'humano' as const },
    { key: 'b', name: 'B', kind: 'agente' as const },
  ];

  it('coloca las ramas de una decisión en la misma columna si van a carriles distintos', () => {
    const steps = [step('ini', 'a', 'inicio'), step('d', 'a', 'decision'), step('x', 'a'), step('y', 'b'), step('fin', 'a', 'fin')];
    const edges = [
      { from: 'ini', to: 'd', label: null },
      { from: 'd', to: 'x', label: 'Sí' },
      { from: 'd', to: 'y', label: 'No' },
      { from: 'x', to: 'fin', label: null },
      { from: 'y', to: 'fin', label: null },
    ];
    const { placed } = layoutProcess({ steps, edges, lanes });
    const col = Object.fromEntries(placed.map((p) => [p.step.key, p.col]));
    expect(col.x).toBe(2);
    expect(col.y).toBe(2);
    expect(col.fin).toBe(3);
  });

  it('no superpone pasos en la misma celda y añade carril para pasos sin carril', () => {
    const steps = [step('p1', 'a'), step('p2', null)];
    const { placed, lanes: out } = layoutProcess({ steps, edges: [], lanes });
    expect(out[out.length - 1]?.key).toBe('__none__');
    const cells = new Set(placed.map((p) => `${p.col}:${p.row}`));
    expect(cells.size).toBe(placed.length);
  });

  it('ignora los retornos al calcular columnas', () => {
    const steps = [step('a1', 'a'), step('a2', 'b')];
    const edges = [
      { from: 'a1', to: 'a2', label: null },
      { from: 'a2', to: 'a1', label: 'Rehacer' },
    ];
    const { placed } = layoutProcess({ steps, edges, lanes });
    expect(placed.map((p) => p.col)).toEqual([0, 1]);
  });
});

describe('wrapText', () => {
  it('parte por palabras y trunca con elipsis', () => {
    expect(wrapText('Registrar facturas emitidas y recibidas', 19, 3)).toEqual(['Registrar facturas', 'emitidas y', 'recibidas']);
    const lines = wrapText('uno dos tres cuatro cinco seis siete ocho', 8, 2);
    expect(lines).toHaveLength(2);
    expect(lines[1].endsWith('…')).toBe(true);
  });
});
