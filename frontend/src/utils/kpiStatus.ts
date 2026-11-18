/**
 * Evaluación semántica de KPIs: mapeo intent → color de valor y fondo de tarjeta.
 * Alineado con TableChipIntent y designTokens.colors.
 */

import { alpha, type SxProps, type Theme } from '@mui/material';
import type { TableChipIntent } from '../theme/tableChipStyles';
import { colors } from '../theme/designTokens';

export type KpiResultIntent = TableChipIntent;

export type KpiStripTone = 'default' | 'warning' | 'highlight' | 'success' | 'error' | 'info';

export interface KpiStripVisualStyle {
  valueColor?: string;
  tone?: KpiStripTone;
}

export interface KpiNumericLimits {
  limiteSuperiorAlerta?: number;
  limiteSuperiorWarning?: number;
  limiteInferiorAlerta?: number;
  limiteInferiorWarning?: number;
}

/** Umbrales PR FV operativo (coherente con PR_REF ≈ 0,64 as-built PVSyst). */
export const FV_PR_UMBRAL_BUENO = 0.58;
export const FV_PR_UMBRAL_ACEPTABLE = 0.45;

export function kpiIntentToStyle(intent: KpiResultIntent | undefined): KpiStripVisualStyle {
  switch (intent) {
    case 'success':
      return { valueColor: colors.success.main, tone: 'success' };
    case 'warning':
      return { valueColor: colors.warning.main, tone: 'warning' };
    case 'error':
      return { valueColor: colors.error.main, tone: 'error' };
    case 'info':
      return { valueColor: colors.info.main, tone: 'info' };
    case 'primary':
      return { valueColor: colors.primary.main, tone: 'highlight' };
    case 'accent':
      return { valueColor: colors.accentSecondary.main, tone: 'highlight' };
    default:
      return {};
  }
}

export function kpiIntentToValueColor(intent: KpiResultIntent | undefined): string | undefined {
  return kpiIntentToStyle(intent).valueColor;
}

export function toneCellSx(tone: KpiStripTone | undefined): Record<string, unknown> {
  if (tone === 'success') {
    return {
      bgcolor: alpha(colors.success.main, 0.08),
      border: `1px solid ${alpha(colors.success.main, 0.22)}`,
    };
  }
  if (tone === 'error') {
    return {
      bgcolor: alpha(colors.error.main, 0.08),
      border: `1px solid ${alpha(colors.error.main, 0.22)}`,
    };
  }
  if (tone === 'warning') {
    return {
      bgcolor: alpha(colors.warning.main, 0.08),
      border: `1px solid ${alpha(colors.warning.main, 0.22)}`,
    };
  }
  if (tone === 'info') {
    return {
      bgcolor: alpha(colors.info.main, 0.08),
      border: `1px solid ${alpha(colors.info.main, 0.22)}`,
    };
  }
  if (tone === 'highlight') {
    return {
      bgcolor: alpha(colors.primary.main, 0.06),
      border: `1px solid ${alpha(colors.primary.main, 0.18)}`,
    };
  }
  return { bgcolor: 'action.hover' };
}

export function kpiIntentToCellSx(intent: KpiResultIntent | undefined): SxProps<Theme> | undefined {
  const { tone } = kpiIntentToStyle(intent);
  if (!tone || intent === 'neutral' || !intent) return undefined;
  return toneCellSx(tone);
}

export function kpiIntentFromBooleanOk(
  ok: boolean | null | undefined,
  options?: { invert?: boolean }
): KpiResultIntent {
  if (ok == null) return 'neutral';
  const positive = options?.invert ? !ok : ok;
  return positive ? 'success' : 'warning';
}

export function kpiIntentFromAlert(active: boolean | null | undefined): KpiResultIntent {
  if (!active) return 'neutral';
  return 'warning';
}

export function kpiIntentFromCount(
  count: number | null | undefined,
  thresholds: { warnAbove?: number; errorAbove?: number } = {}
): KpiResultIntent {
  if (count == null || count <= 0) return 'success';
  const { warnAbove = 1, errorAbove = 3 } = thresholds;
  if (count >= errorAbove) return 'error';
  if (count >= warnAbove) return 'warning';
  return 'warning';
}

export function kpiIntentFromPctHigherIsBetter(
  pct: number | null | undefined,
  good: number,
  acceptable: number
): KpiResultIntent {
  if (pct == null || Number.isNaN(pct)) return 'neutral';
  if (pct >= good) return 'success';
  if (pct >= acceptable) return 'warning';
  return 'error';
}

export function kpiIntentFromDeltaPct(
  deltaPct: number | null | undefined,
  options: { higherIsBetter?: boolean; warnAbsPct?: number; errorAbsPct?: number } = {}
): KpiResultIntent {
  if (deltaPct == null || Number.isNaN(deltaPct)) return 'neutral';
  const { higherIsBetter = false, warnAbsPct = 10, errorAbsPct = 20 } = options;
  const favorable = higherIsBetter ? deltaPct > 0 : deltaPct < 0;
  const adverse = higherIsBetter ? deltaPct < 0 : deltaPct > 0;
  const abs = Math.abs(deltaPct);
  if (favorable && abs >= 5) return 'success';
  if (!adverse || abs < warnAbsPct) return 'neutral';
  if (abs >= errorAbsPct) return 'error';
  return 'warning';
}

export function kpiIntentFromNumericLimits(
  value: number | null | undefined,
  limits: KpiNumericLimits
): KpiResultIntent {
  if (value == null || Number.isNaN(value)) return 'neutral';
  if (limits.limiteSuperiorAlerta !== undefined && value >= limits.limiteSuperiorAlerta) {
    return 'error';
  }
  if (limits.limiteSuperiorWarning !== undefined && value >= limits.limiteSuperiorWarning) {
    return 'warning';
  }
  if (limits.limiteInferiorAlerta !== undefined && value <= limits.limiteInferiorAlerta) {
    return 'error';
  }
  if (limits.limiteInferiorWarning !== undefined && value <= limits.limiteInferiorWarning) {
    return 'warning';
  }
  return 'neutral';
}

export function kpiIntentFromFvPr(pr: number | null | undefined): KpiResultIntent {
  return kpiIntentFromPctHigherIsBetter(pr, FV_PR_UMBRAL_BUENO, FV_PR_UMBRAL_ACEPTABLE);
}

export function kpiIntentFromCurtailment(
  kwh: number | null | undefined,
  pct: number | null | undefined
): KpiResultIntent {
  if (kwh == null || kwh <= 0) return 'neutral';
  if (pct != null && pct >= 25) return 'error';
  if (pct != null && pct >= 10) return 'warning';
  return 'warning';
}

export interface KpiStripItemLike {
  intent?: KpiResultIntent;
  tone?: KpiStripTone;
  valueColor?: string;
}

/** Resuelve intent → valueColor/tone cuando no vienen explícitos. */
export function resolveKpiStripItem<T extends KpiStripItemLike>(item: T): T {
  if (!item.intent || item.intent === 'neutral') return item;
  const style = kpiIntentToStyle(item.intent);
  return {
    ...item,
    valueColor: item.valueColor ?? style.valueColor,
    tone: item.tone ?? style.tone,
  };
}
