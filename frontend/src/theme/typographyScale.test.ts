import { describe, expect, it } from 'vitest';
import {
  snapToTypeScale,
  TYPE_SCALE_STEPS,
  typeScale,
  typeScaleCssVars,
} from './typographyScale';

describe('typeScale', () => {
  it('tiene peldaños enteros crecientes sin medios píxeles', () => {
    const steps = [...TYPE_SCALE_STEPS];
    expect(steps).toEqual([11, 12, 14, 16, 18, 22, 28, 32]);
    expect(steps.every((n) => Number.isInteger(n))).toBe(true);
    expect(steps).toEqual([...steps].sort((a, b) => a - b));
  });

  it('expone variables CSS para cada peldaño', () => {
    expect(typeScaleCssVars['--kiril-fs-body']).toBe(`${typeScale.body}px`);
    expect(typeScaleCssVars['--kiril-fs-page']).toBe(`${typeScale.page}px`);
  });

  it('acerca tamaños ad hoc al peldaño más cercano', () => {
    expect(snapToTypeScale(9.5)).toBe('micro');
    expect(snapToTypeScale(11.5)).toBe('caption');
    expect(snapToTypeScale(12.5)).toBe('caption');
    expect(snapToTypeScale(13)).toBe('body');
    expect(snapToTypeScale(13.5)).toBe('body');
    expect(snapToTypeScale(14.5)).toBe('body');
    expect(snapToTypeScale(15)).toBe('subtitle');
    expect(snapToTypeScale(16)).toBe('subtitle');
    expect(snapToTypeScale(20)).toBe('page');
    expect(snapToTypeScale(22)).toBe('page');
    expect(snapToTypeScale(28)).toBe('heading');
  });
});
