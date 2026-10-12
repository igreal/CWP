import { describe, expect, it } from 'vitest';
import { duration, pct } from './spiderApi';

describe('spiderApi · formatos', () => {
  it('formatea duraciones', () => {
    expect(duration(null)).toBe('—');
    expect(duration(120)).toBe('2 min');
    expect(duration(3 * 3600 + 5 * 60)).toBe('3 h 05 min');
    expect(duration(2 * 86400 + 4 * 3600)).toBe('2 d 4 h');
  });
  it('formatea porcentajes', () => {
    expect(pct(0.256)).toBe('26 %');
    expect(pct(undefined)).toBe('—');
  });
});
