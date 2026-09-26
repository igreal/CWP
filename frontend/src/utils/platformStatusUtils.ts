import type { TableChipIntent } from '../theme/tableChipStyles';

const STATUS_LABELS: Record<string, string> = {
  borrador: 'Borrador',
  prototipo: 'Prototipo',
  publicado: 'Publicado',
  archivado: 'Archivado',
  activo: 'Activo',
  productivo: 'Productivo',
};

export function platformStatusLabel(status: string): string {
  return STATUS_LABELS[status] || status;
}

export function platformStatusIntent(status: string): TableChipIntent {
  if (status === 'publicado' || status === 'activo' || status === 'productivo') return 'success';
  if (status === 'borrador' || status === 'prototipo') return 'warning';
  if (status === 'archivado') return 'neutral';
  return 'neutral';
}

export function governanceIntent(governance: string): TableChipIntent {
  const g = (governance || '').toLowerCase().trim();
  if (!g) return 'warning';
  if (g.includes('lectura') || g === 'read') return 'info';
  if (g === 'external' || g.includes('efecto externo') || g.includes('externo')) return 'error';
  if (g.includes('escritura') || g === 'write') return 'warning';
  if (g === 'legacy' || g.includes('legado')) return 'neutral';
  return 'warning';
}
