import { describe, expect, it } from 'vitest';
import { normalizeDashboardSummary } from './dashboardSummary';

describe('normalizeDashboardSummary', () => {
  it('rellena usage.currency si el payload no trae usage', () => {
    const summary = normalizeDashboardSummary({
      agents_total: 4,
      agents_enabled: 3,
    });

    expect(summary).not.toBeNull();
    expect(summary?.usage.currency).toBe('USD');
    expect(summary?.usage.llm_calls).toBe(0);
    expect(summary?.ops.cycles_open).toBe(0);
    expect(summary?.by_agent).toEqual([]);
    expect(summary?.daily).toEqual([]);
    expect(summary?.agents_total).toBe(4);
  });

  it('conserva el usage cuando el contrato es completo', () => {
    const summary = normalizeDashboardSummary({
      usage: { estimated_cost: 1.25, currency: 'EUR', llm_calls: 9 },
      ops: { cycles_open: 2 },
      daily: [{ date: '2026-09-16', llm_calls: 1, estimated_cost: 0.1 }],
    });

    expect(summary?.usage.currency).toBe('EUR');
    expect(summary?.usage.estimated_cost).toBe(1.25);
    expect(summary?.usage.llm_calls).toBe(9);
    expect(summary?.ops.cycles_open).toBe(2);
    expect(summary?.daily).toHaveLength(1);
  });

  it('normaliza el periodo y las llamadas sin tarifa', () => {
    const summary = normalizeDashboardSummary({
      period: 'month',
      period_start: '2026-09-01',
      usage: { unpriced_calls: 3, unpriced_deployments: ['gpt-x', 7] },
    });

    expect(summary?.period).toBe('month');
    expect(summary?.period_start).toBe('2026-09-01');
    expect(summary?.usage.unpriced_calls).toBe(3);
    expect(summary?.usage.unpriced_deployments).toEqual(['gpt-x']);

    const fallback = normalizeDashboardSummary({ period: 'otro' });
    expect(fallback?.period).toBe('rolling');
    expect(fallback?.usage.unpriced_calls).toBe(0);
  });

  it('devuelve null si la API no mandó un objeto', () => {
    expect(normalizeDashboardSummary(null)).toBeNull();
    expect(normalizeDashboardSummary('ok')).toBeNull();
    expect(normalizeDashboardSummary([])).toBeNull();
  });
});
