import type { ReactNode } from 'react';
import type { TableChipIntent } from '../theme/tableChipStyles';

const PRESERVE_LABEL = new Set(['ON', 'OFF', 'RW', 'RO', 'SN', 'OK', 'BACnet', 'CSV', 'JSON', 'XML', 'PDF']);

export function formatTableChipLabel(value: string): string {
  const trimmed = value.trim();
  if (!trimmed) return trimmed;
  if (PRESERVE_LABEL.has(trimmed)) return trimmed;

  if (/^[A-Z0-9][A-Z0-9_]*$/.test(trimmed)) {
    return trimmed
      .toLowerCase()
      .split('_')
      .filter(Boolean)
      .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
      .join(' ');
  }

  return trimmed;
}

export function resolveTableChipDisplayLabel(label: ReactNode): ReactNode {
  if (typeof label === 'string') return formatTableChipLabel(label);
  return label;
}

export function booleanActivoIntent(active: boolean): TableChipIntent {
  return active ? 'success' : 'warning';
}

export function booleanVerificadoIntent(verified: boolean): TableChipIntent {
  return verified ? 'success' : 'warning';
}

export function roleNameIntent(roleName?: string | null): TableChipIntent {
  if (roleName === 'super_admin') return 'accent';
  if (roleName === 'admin') return 'primary';
  if (roleName === 'auditor') return 'info';
  return 'neutral';
}
