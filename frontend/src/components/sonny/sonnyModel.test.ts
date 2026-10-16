import { describe, expect, it } from 'vitest';
import { EXPRESSIONS, MOODS, PLATFORM_SEED, moodForStep, moodReducer, sonnyPoints, sonnyVariant, SONNY_EXPRESSIONS } from './sonnyModel';

describe('Sonny', () => {
  it('la variante es determinista y cambia con «#n»', () => {
    expect(sonnyVariant('dw-03-redactor')).toEqual(sonnyVariant('DW-03-REDACTOR'));
    const vs = new Set(Array.from({ length: 16 }, (_, i) => JSON.stringify(sonnyVariant(`dw-03-redactor#${i}`))));
    expect(vs.size).toBeGreaterThan(6);
  });

  it('el Sonny de Kiril lleva antena con punta roja', () => {
    expect(sonnyVariant(PLATFORM_SEED).accessory).toBe('antena');
    const dots = sonnyPoints({ expression: 'neutral', variant: sonnyVariant(null) });
    expect(dots.some((d) => d.part === 'acc' && d.tone === 'red')).toBe(true);
  });

  it('todas las expresiones y moods dibujan cara y corazón', () => {
    for (const e of SONNY_EXPRESSIONS) {
      const dots = sonnyPoints({ expression: e, variant: { accessory: 'gafas', pattern: 'rayas' } });
      expect(dots.filter((d) => d.part === 'eye').length).toBeGreaterThan(2);
      expect(dots.some((d) => d.part === 'heart')).toBe(true);
    }
    for (const m of Object.values(MOODS)) expect(EXPRESSIONS[m.expression]).toBeTruthy();
    const talk = sonnyPoints({ expression: 'neutral', variant: sonnyVariant('x'), talk: [0, 1, 3, 3, 1, 0] });
    expect(talk.filter((d) => d.part === 'mouth').length).toBe(14);
  });

  it('eventos de la conversación y pasos del proceso', () => {
    const t0 = 1000;
    let s = moodReducer({ mood: 'disponible' }, { type: 'enviado' }, t0);
    expect(s.mood).toBe('pensando');
    s = moodReducer(s, { type: 'tool_call', name: 'sheets_consultar' }, t0);
    expect(s).toEqual({ mood: 'herramienta', tool: 'sheets_consultar' });
    s = moodReducer(s, { type: 'error' }, t0);
    expect(s.mood).toBe('fallo');
    expect(moodReducer(s, { type: 'reposo' }, t0 + 1000).mood).toBe('fallo');
    expect(moodReducer(s, { type: 'reposo' }, t0 + 5000).mood).toBe('disponible');
    expect(moodForStep('en_ejecucion')).toBe('trabajando');
    expect(moodForStep('bloqueado')).toBe('bloqueado');
  });
});
