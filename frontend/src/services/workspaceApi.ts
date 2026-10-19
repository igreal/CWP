/** CWP 5.0 · contexto (empresa / departamento), departamentos, marca, paquetes .cwpkg y cuotas. */
import { apiService } from './api';

const h = () => apiService.http;

export type MemberLevel = 'company_admin' | 'dept_admin' | 'user';

export interface DepartmentInfo {
  id: string;
  slug: string;
  name: string;
  color: string;
  label: string;
  description?: string | null;
  is_default: boolean;
  active: boolean;
  sort_order: number;
  counts?: { agentes: number; skills: number; areas_conocimiento_propias: number; personas: number };
}

export interface TenantBrand {
  id: string;
  slug: string;
  name: string;
  logo: string | null;
  brand_color: string | null;
  status?: string;
}

export interface WorkspaceContextInfo {
  tenant: TenantBrand | null;
  department: DepartmentInfo | null;
  level: MemberLevel;
  is_superadmin: boolean;
  can_switch: boolean;
  departments: DepartmentInfo[];
  tenants?: TenantBrand[];
}

export interface MemberInfo {
  user_id: string;
  email: string;
  name: string;
  level: MemberLevel;
  is_owner: boolean;
  active: boolean;
  department: DepartmentInfo | null;
}

export interface PackageRelease {
  id: string;
  paquete: string;
  version: string;
  nombre: string;
  tipo: 'company' | 'addon';
  proveedor: string | null;
  descripcion: string | null;
  sha256: string;
  firmado: boolean;
  tamano: number;
  precio_cents: number | null;
  empresa: { slug?: string | null; nombre?: string | null; logo?: string | null; color?: string | null };
  departamentos: { slug: string; name: string; color?: string | null; label?: string | null }[];
  resumen: Record<string, unknown>;
  subido: string | null;
  instalaciones: number | null;
}

export type PackageAction =
  | 'nuevo'
  | 'existente'
  | 'actualizar'
  | 'sin_cambios'
  | 'personalizado'
  | 'conflicto'
  | 'retirado';

export interface PackageItem {
  tipo: string;
  clave: string;
  nombre: string;
  accion: PackageAction;
  departamento: string | null;
  detalle: string | null;
}

export interface PackagePreview {
  paquete: PackageRelease;
  empresa: string;
  empresa_nueva: boolean;
  version_instalada: string | null;
  resumen: { acciones: Record<string, number>; por_tipo: Record<string, Record<string, number>> };
  elementos: PackageItem[];
  avisos: string[];
}

export interface PackageInstall {
  id: string;
  empresa_id: string;
  empresa: string | null;
  paquete: string;
  version: string;
  version_anterior: string | null;
  estado: 'aplicado' | 'revertido' | 'fallido';
  resumen: { acciones?: Record<string, number>; empresa_nueva?: boolean; avisos?: string[] };
  opciones: Record<string, unknown>;
  fecha: string | null;
  revertido: string | null;
  cambios: number;
  documentos: number;
}

export interface InstallOptions {
  empresa?: string;
  sobrescribir?: boolean;
  responsable_email?: string;
  responsable_password?: string;
  agentes_activos?: boolean;
}

export interface McpCatalogItem {
  slug: string;
  nombre: string;
  dominio: string | null;
  endpoint: string | null;
  simulado: boolean;
  credenciales: string | null;
  tools: number;
  origen: string | null;
}

export interface QuotaStatus {
  max_concurrentes: number;
  activos: number;
  presupuesto_diario_cents: number;
  gasto_hoy_cents: number;
  pausada: boolean;
  motivo: string | null;
  hasta: string | null;
}

export const ACTION_LABEL: Record<PackageAction, string> = {
  nuevo: 'Nuevo',
  existente: 'Ya existe (se conserva)',
  actualizar: 'Se actualiza',
  sin_cambios: 'Sin cambios',
  personalizado: 'Personalizado (se conserva)',
  conflicto: 'Conflicto (se conserva lo del cliente)',
  retirado: 'Retirado del paquete (se conserva)',
};

export const LEVEL_LABEL: Record<MemberLevel, string> = {
  company_admin: 'Admin de empresa',
  dept_admin: 'Admin de departamento',
  user: 'Usuario',
};

/** Lee un fichero de imagen como data URL (logo de la empresa). */
export function fileToDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ''));
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

/** Texto legible (negro o blanco) sobre un color de fondo #RRGGBB. */
export function contrastText(hex: string | null | undefined): string {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex || '');
  if (!m) return '#FFFFFF';
  const n = parseInt(m[1], 16);
  const r = (n >> 16) & 255;
  const g = (n >> 8) & 255;
  const b = n & 255;
  const lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
  return lum > 0.6 ? '#111111' : '#FFFFFF';
}

export const workspaceApi = {
  // ── contexto ──
  context: async (): Promise<WorkspaceContextInfo> => (await h().get('/contexto')).data,
  switchContext: async (tenant?: string, department?: string) =>
    (await h().post('/contexto/cambiar', { tenant: tenant || null, department: department || null })).data,

  // ── departamentos ──
  departments: async (): Promise<DepartmentInfo[]> => (await h().get('/departamentos')).data,
  createDepartment: async (payload: { slug: string; name: string; color?: string; label?: string; description?: string }) =>
    (await h().post('/departamentos', payload)).data as DepartmentInfo,
  updateDepartment: async (ref: string, payload: Partial<DepartmentInfo>) =>
    (await h().patch(`/departamentos/${encodeURIComponent(ref)}`, payload)).data as DepartmentInfo,
  deleteDepartment: async (ref: string) => {
    await h().delete(`/departamentos/${encodeURIComponent(ref)}`);
  },
  setBranding: async (payload: { logo?: string; brand_color?: string }) =>
    (await h().put('/departamentos/marca', payload)).data as { logo: string | null; brand_color: string | null },
  members: async (): Promise<MemberInfo[]> => (await h().get('/departamentos/miembros')).data,
  updateMember: async (userId: string, payload: { department?: string; level?: MemberLevel }) =>
    (await h().patch(`/departamentos/miembros/${userId}`, payload)).data,

  // ── paquetes (superadmin) ──
  packages: async (): Promise<PackageRelease[]> => (await h().get('/superadmin/paquetes')).data,
  uploadPackage: async (file: File): Promise<{ paquete: PackageRelease; avisos: string[]; nuevo: boolean }> => {
    const fd = new FormData();
    fd.append('fichero', file);
    return (await h().post('/superadmin/paquetes', fd, { timeout: 300000 })).data;
  },
  previewPackage: async (id: string, opts: InstallOptions): Promise<PackagePreview> =>
    (await h().post(`/superadmin/paquetes/${id}/vista-previa`, opts, { timeout: 300000 })).data,
  installPackage: async (id: string, opts: InstallOptions) =>
    (await h().post(`/superadmin/paquetes/${id}/instalar`, { ...opts, confirmar: true }, { timeout: 600000 })).data as {
      instalacion: PackageInstall;
      elementos: PackageItem[];
      avisos: string[];
      documentos_escritos: number;
    },
  installs: async (empresa?: string): Promise<PackageInstall[]> =>
    (await h().get('/superadmin/paquetes/instalaciones', { params: empresa ? { empresa } : {} })).data,
  rollbackInstall: async (id: string) =>
    (await h().post(`/superadmin/paquetes/instalaciones/${id}/revertir`, {}, { timeout: 300000 })).data,
  mcpCatalog: async (): Promise<McpCatalogItem[]> => (await h().get('/superadmin/mcp-catalogo')).data,

  // ── cuotas 24/7 (superadmin) ──
  quotas: async (tenantId: string): Promise<QuotaStatus> => (await h().get(`/superadmin/tenants/${tenantId}/cuotas`)).data,
  setQuotas: async (
    tenantId: string,
    payload: { max_concurrentes?: number; presupuesto_diario_cents?: number; pausada?: boolean },
  ): Promise<QuotaStatus> => (await h().put(`/superadmin/tenants/${tenantId}/cuotas`, payload)).data,
};
