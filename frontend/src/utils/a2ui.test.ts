import { describe, expect, it } from 'vitest';
import { getPointer, headingOf, resolveValue, setPointer } from './a2ui';

describe('a2ui', () => {
  it('lee y escribe JSON Pointer sin mutar', () => {
    const data = { form: { name: 'Ana' } };
    expect(getPointer(data, '/form/name')).toBe('Ana');
    const next = setPointer(data, '/form/extra/x', 1);
    expect(getPointer(next, '/form/extra/x')).toBe(1);
    expect(data).toEqual({ form: { name: 'Ana' } });
  });

  it('resuelve el context de una acción en profundidad', () => {
    expect(resolveValue({ a: { '@path': '/x' }, b: [1, { '@path': '/y/z' }] }, { x: 'uno', y: { z: 2 } })).toEqual({
      a: 'uno',
      b: [1, 2],
    });
  });

  it('interpreta títulos markdown', () => {
    expect(headingOf('## Hola')).toEqual({ level: 2, text: 'Hola' });
    expect(headingOf('Hola')).toEqual({ level: 0, text: 'Hola' });
  });
});
