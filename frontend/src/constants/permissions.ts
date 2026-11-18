import { CWP_NAV } from './nav';

const PAGE_LABEL_BY_ID: Record<string, string> = {};
for (const group of CWP_NAV) {
  for (const item of group.items) {
    PAGE_LABEL_BY_ID[item.id] = item.label;
  }
}

export const PERMISSION_SECTION_ORDER = ['trabajo', 'organizacion', 'transformacion', 'supervision', 'plataforma', 'sistema'] as const;

export const PERMISSION_SECTION_LABELS: Record<string, string> = {
  trabajo: 'Mi trabajo',
  organizacion: 'Organización',
  transformacion: 'Transformación (Spider)',
  supervision: 'Supervisión',
  plataforma: 'Plataforma',
  sistema: 'Sistema',
};

const PAGE_SECTION: Record<string, string> = {
  inbox: 'trabajo',
  organigrama: 'organizacion',
  procesos: 'organizacion',
  descubrimiento: 'transformacion',
  transformacion: 'transformacion',
  dashboard: 'supervision',
  'ciclo-vida': 'supervision',
  auditoria: 'supervision',
  mensajeria: 'supervision',
  constelacion: 'trabajo',
  documentos: 'trabajo',
  expedientes: 'trabajo',
  agentes: 'plataforma',
  capacidades: 'plataforma',
  mcps: 'plataforma',
  conocimiento: 'plataforma',
  usuarios: 'sistema',
  gobierno: 'sistema',
  config: 'sistema',
};

export function normalizeViewIdFromPermission(name: string): string | null {
  if (name === 'VIEW_PLATFORM_USERS' || name === 'EDIT_PLATFORM_USERS') return 'usuarios';
  if (name === 'VIEW_PLATFORM_ROLES' || name === 'EDIT_PLATFORM_ROLES') return 'usuarios';
  const match = name.match(/^(?:VIEW|EDIT)_PAGE_([A-Z0-9_]+)$/);
  if (!match) return null;
  return match[1].toLowerCase().replace(/_/g, '-');
}

export function permissionSection(name: string): string {
  const viewId = normalizeViewIdFromPermission(name);
  if (viewId && PAGE_SECTION[viewId]) return PAGE_SECTION[viewId];
  if (name.startsWith('DISCOVERY_')) return 'transformacion';
  if (name.includes('PLATFORM')) return 'sistema';
  return 'sistema';
}

export function permissionLabel(name: string, description?: string | null): string {
  if (description?.trim()) return description.trim();
  if (name.startsWith('VIEW_PLATFORM_')) return `Ver ${name.replace('VIEW_PLATFORM_', '').toLowerCase()}`;
  if (name.startsWith('EDIT_PLATFORM_')) return `Editar ${name.replace('EDIT_PLATFORM_', '').toLowerCase()}`;
  const viewId = normalizeViewIdFromPermission(name);
  const pageLabel = viewId ? PAGE_LABEL_BY_ID[viewId] : null;
  if (pageLabel) {
    return name.startsWith('EDIT_') ? `Editar · ${pageLabel}` : `Ver · ${pageLabel}`;
  }
  return name;
}
