/** API de la plataforma multiempresa: alta pública, ajustes de empresa y consola del operador. */
import axios from 'axios';
import { apiService } from './api';

const API_URL = import.meta.env.VITE_API_URL || '/api';
const publicHttp = axios.create({ baseURL: API_URL, timeout: 30000 });

export interface PlanInfo {
  id: string;
  code: string;
  name: string;
  description?: string | null;
  price_month_cents: number;
  currency: string;
  trial_days: number;
  max_users?: number | null;
  max_agents?: number | null;
  monthly_tokens?: number | null;
  allowed_models: string[];
  features: Record<string, unknown>;
  is_public: boolean;
  active: boolean;
  sort_order: number;
  stripe_price_id?: string | null;
}

export interface PlatformInfo {
  base_domain: string | null;
  signup_enabled: boolean;
  stripe: boolean;
  stripe_publishable_key: string | null;
}

export interface Template {
  code: string;
  name: string;
  description?: string;
}

export interface SignupPayload {
  empresa: string;
  slug: string;
  nombre: string;
  apellidos?: string;
  email: string;
  password: string;
  plan: string;
  plantilla?: string;
  acepta_condiciones: boolean;
}

export interface SignupResult {
  slug: string;
  url: string;
  checkout_url: string | null;
  prueba_dias: number;
  plantilla: unknown;
}

export interface TenantUsage {
  usuarios?: number;
  max_usuarios?: number | null;
  agentes?: number;
  max_agentes?: number | null;
  tokens_mes?: number;
  max_tokens_mes?: number | null;
  mes?: string;
}

export interface TenantInfo {
  id: string;
  slug: string;
  nombre: string;
  estado: string;
  url: string;
  prueba_hasta: string | null;
  plan: PlanInfo | null;
  suscripcion: { estado: string | null; fin_periodo: string | null; cliente: boolean };
  cobros_disponibles: boolean;
  ia_modelo: string | null;
  uso: TenantUsage;
}

export interface ModelRef {
  ref: string;
  provider: string;
  provider_name: string;
  model: string;
  label: string;
  input_per_1m?: number | null;
  output_per_1m?: number | null;
}

export interface TenantLlm {
  modelos: ModelRef[];
  por_defecto: string | null;
  efectivo: string | null;
}

export interface Integration {
  provider: string;
  nombre: string;
  disponible: boolean;
  estado: string;
  cuenta: string | null;
  conectado_en: string | null;
}

export interface RedEstado {
  configurado: boolean;
  estado: string;
  cuenta?: string | null;
  expira?: string | null;
  conectado_en?: string | null;
}

export interface RedesSummary {
  departamentos: { slug: string; nombre: string }[];
  redes: Record<string, Record<string, RedEstado>>;
}

export interface ContaPlusCompany {
  codigo: string;
  nombre: string;
  comunidad: string | null;
  ficheros: string[];
  lista: boolean;
}

export interface ContaPlusBatch {
  empresa: string;
  estado: 'pendientes' | 'importados';
  lote: string;
  creado?: string;
  origen?: string | null;
  primer_asiento?: number;
  ultimo_asiento?: number;
  asientos?: number;
  total?: string;
}

export interface MyTenant {
  slug: string;
  nombre: string;
  url: string;
  actual: boolean;
}

export interface AdminTenant {
  id: string;
  slug: string;
  nombre: string;
  estado: string;
  plan: string | null;
  plan_nombre: string | null;
  prueba_hasta: string | null;
  suscripcion: string | null;
  cliente_stripe: string | null;
  usuarios: number;
  tokens_mes: number;
  ia_modelo: string | null;
  url: string;
  creada: string | null;
}

export interface LlmModel {
  id: string;
  label?: string;
  input_per_1m?: number | null;
  output_per_1m?: number | null;
}

export interface LlmProviderInfo {
  id?: string;
  slug: string;
  name: string;
  kind: 'openai' | 'azure';
  preset?: string | null;
  base_url?: string | null;
  api_version?: string | null;
  models: LlmModel[];
  enabled: boolean;
  is_default: boolean;
  api_key?: string | null;
  headers?: Record<string, string>;
}

export interface LlmPreset {
  preset: string;
  name: string;
  kind: 'openai' | 'azure';
  base_url: string;
  needs_key: boolean;
  models: LlmModel[];
}

export interface PlatformSummary {
  empresas_por_estado: Record<string, number>;
  mrr_cents: number;
  empresas: number;
}

const h = () => apiService.http;

export const platformApi = {
  // ── público ──
  info: async (): Promise<PlatformInfo> => (await publicHttp.get('/public/info')).data,
  plans: async (): Promise<PlanInfo[]> => (await publicHttp.get('/public/plans')).data,
  templates: async (): Promise<Template[]> => (await publicHttp.get('/public/templates')).data,
  slugAvailable: async (slug: string): Promise<{ available: boolean; slug?: string; reason?: string | null }> =>
    (await publicHttp.get('/public/slug-available', { params: { slug } })).data,
  signup: async (payload: SignupPayload): Promise<SignupResult> => (await publicHttp.post('/public/signup', payload)).data,

  // ── empresa ──
  tenantInfo: async (): Promise<TenantInfo> => (await h().get('/tenant/info')).data,
  updateTenant: async (nombre: string): Promise<TenantInfo> => (await h().patch('/tenant/info', { nombre })).data,
  tenantLlm: async (): Promise<TenantLlm> => (await h().get('/tenant/llm')).data,
  setTenantLlm: async (por_defecto: string | null): Promise<TenantLlm> =>
    (await h().put('/tenant/llm', { por_defecto })).data,
  testTenantLlm: async (por_defecto: string | null): Promise<Record<string, unknown>> =>
    (await h().post('/tenant/llm/probar', { por_defecto }, { timeout: 120000 })).data,
  llmSubs: async (): Promise<LlmSub[]> => (await h().get('/tenant/ia/suscripciones')).data,
  createLlmSub: async (p: LlmSubIn): Promise<LlmSub> => (await h().post('/tenant/ia/suscripciones', p)).data,
  updateLlmSub: async (id: string, p: LlmSubIn): Promise<LlmSub> =>
    (await h().put(`/tenant/ia/suscripciones/${id}`, p)).data,
  deleteLlmSub: async (id: string): Promise<void> => { await h().delete(`/tenant/ia/suscripciones/${id}`); },
  testLlmSub: async (id: string): Promise<Record<string, unknown>> =>
    (await h().post(`/tenant/ia/suscripciones/${id}/probar`)).data,
  tenantBranding: async (): Promise<TenantBranding> => (await h().get('/tenant/branding')).data,
  setTenantBranding: async (p: { logo?: string | null; color?: string | null }): Promise<{ logo: boolean; color: string | null }> =>
    (await h().put('/tenant/branding', p)).data,
  billingPlans: async (): Promise<PlanInfo[]> => (await h().get('/tenant/billing/plans')).data,
  checkout: async (plan: string): Promise<{ url: string }> => (await h().post('/tenant/billing/checkout', { plan })).data,
  portal: async (): Promise<{ url: string }> => (await h().post('/tenant/billing/portal')).data,
  myTenants: async (): Promise<MyTenant[]> => (await h().get('/tenant/mis-empresas')).data,

  emailIntegration: async (): Promise<Record<string, unknown> & { configurado: boolean; estado: string }> =>
    (await h().get('/tenant/integraciones/email')).data,
  setEmailIntegration: async (p: { imap_host: string; smtp_host: string; usuario: string; password: string;
    imap_port?: number; smtp_port?: number; remitente?: string; nombre_remitente?: string; carpeta?: string }) =>
    (await h().put('/tenant/integraciones/email', p)).data,
  deleteEmailIntegration: async (): Promise<void> => { await h().delete('/tenant/integraciones/email'); },
  testEmailIntegration: async (p: { imap_host: string; smtp_host: string; usuario: string; password: string;
    imap_port?: number; smtp_port?: number }) =>
    (await h().post('/tenant/integraciones/email/probar', p)).data,
  higgsfieldIntegration: async (): Promise<Record<string, unknown> & { configurado: boolean; estado: string }> =>
    (await h().get('/tenant/integraciones/higgsfield')).data,
  setHiggsfieldIntegration: async (p: { api_key_id: string; api_key_secret: string; base_url?: string }) =>
    (await h().put('/tenant/integraciones/higgsfield', p)).data,
  deleteHiggsfieldIntegration: async (): Promise<void> => { await h().delete('/tenant/integraciones/higgsfield'); },
  testHiggsfieldIntegration: async (p: { api_key_id: string; api_key_secret: string; base_url?: string }) =>
    (await h().post('/tenant/integraciones/higgsfield/probar', p)).data,
  devinIntegration: async (): Promise<{ configurado: boolean; api_url: string | null; org_id: string | null; modelo: string | null; estado: string }> =>
    (await h().get('/tenant/integraciones/devin')).data,
  setDevinIntegration: async (p: { api_key: string; org_id?: string | null; api_url?: string; modelo?: string }) =>
    (await h().put('/tenant/integraciones/devin', p)).data,
  deleteDevinIntegration: async (): Promise<void> => { await h().delete('/tenant/integraciones/devin'); },
  testDevinIntegration: async (p: { api_key: string; org_id?: string | null; api_url?: string }) =>
    (await h().post('/tenant/integraciones/devin/probar', p)).data,
  odooIntegration: async (): Promise<{ configurado: boolean; url: string | null; db: string | null; usuario: string | null; company_id: number | null; estado: string }> =>
    (await h().get('/tenant/integraciones/odoo')).data,
  setOdooIntegration: async (p: { url: string; db: string; usuario: string; api_key: string; company_id?: number | null }) =>
    (await h().put('/tenant/integraciones/odoo', p)).data,
  deleteOdooIntegration: async (): Promise<void> => { await h().delete('/tenant/integraciones/odoo'); },
  testOdooIntegration: async (p: { url: string; db: string; usuario: string; api_key: string }) =>
    (await h().post('/tenant/integraciones/odoo/probar', p)).data,
  integrations: async (): Promise<Integration[]> => (await h().get('/tenant/integraciones')).data.integraciones,
  googleConnect: async (): Promise<{ url: string }> => (await h().post('/tenant/integraciones/google/conectar')).data,
  googleDisconnect: async (): Promise<void> => {
    await h().delete('/tenant/integraciones/google');
  },
  googlePrepare: async (nombre: string, demo: boolean): Promise<{ ok: boolean; alias: Record<string, string> }> =>
    (await h().post('/tenant/integraciones/google/preparar', { nombre, demo }, { timeout: 300000 })).data,
  // ── redes sociales (cuenta por departamento o de empresa) ──
  redes: async (): Promise<RedesSummary> => (await h().get('/tenant/integraciones/redes')).data,
  saveInstagram: async (p: { token: string; app_secret?: string; ig_user_id?: string; departamento?: string | null }) =>
    (await h().put('/tenant/integraciones/redes/instagram', p)).data,
  tiktokIniciar: async (departamento?: string | null): Promise<{ url: string; departamento: string | null }> =>
    (await h().post('/tenant/integraciones/redes/tiktok/iniciar', { departamento: departamento || null })).data,
  tiktokCompletar: async (p: { url: string; departamento?: string | null }) =>
    (await h().post('/tenant/integraciones/redes/tiktok/completar', p)).data,
  youtubeConectar: async (departamento?: string | null): Promise<{ url: string; departamento: string | null }> =>
    (await h().post('/tenant/integraciones/redes/youtube/conectar', { departamento: departamento || null })).data,
  deleteRed: async (red: string, departamento?: string | null): Promise<void> => {
    await h().delete(`/tenant/integraciones/redes/${red}`, { params: departamento ? { departamento } : {} });
  },
  contaplusCompanies: async (): Promise<ContaPlusCompany[]> =>
    (await h().get('/tenant/integraciones/contaplus/empresas')).data.empresas,
  contaplusUpload: async (codigo: string, nombre: string, comunidad: string, files: File[]) => {
    const fd = new FormData();
    fd.append('codigo', codigo);
    fd.append('nombre', nombre);
    fd.append('comunidad', comunidad);
    files.forEach((f) => fd.append('ficheros', f));
    return (await h().post('/tenant/integraciones/contaplus/empresas', fd, { timeout: 300000 })).data;
  },
  contaplusDelete: async (codigo: string): Promise<void> => {
    await h().delete(`/tenant/integraciones/contaplus/empresas/${encodeURIComponent(codigo)}`);
  },
  contaplusBatches: async (): Promise<ContaPlusBatch[]> =>
    (await h().get('/tenant/integraciones/contaplus/lotes')).data.lotes,
  contaplusDownload: async (b: ContaPlusBatch): Promise<Blob> =>
    (
      await h().get(
        `/tenant/integraciones/contaplus/lotes/${encodeURIComponent(b.empresa)}/${encodeURIComponent(b.lote)}/descargar`,
        { params: { estado: b.estado }, responseType: 'blob' },
      )
    ).data,
  contaplusMarkImported: async (b: ContaPlusBatch): Promise<void> => {
    await h().post(
      `/tenant/integraciones/contaplus/lotes/${encodeURIComponent(b.empresa)}/${encodeURIComponent(b.lote)}/importado`,
    );
  },

  // ── operador de la plataforma ──
  summary: async (): Promise<PlatformSummary> => (await h().get('/superadmin/resumen')).data,
  tenants: async (): Promise<AdminTenant[]> => {
    const data = (await h().get('/superadmin/tenants')).data;
    return Array.isArray(data) ? data : data.empresas ?? data.tenants ?? [];
  },
  createTenant: async (payload: {
    slug: string;
    nombre: string;
    plan?: string;
    propietario_email?: string;
    propietario_password?: string;
    plantilla?: string;
  }) => (await h().post('/superadmin/tenants', payload, { timeout: 300000 })).data,
  patchTenant: async (
    id: string,
    payload: { nombre?: string; estado?: string; plan?: string; prueba_hasta?: string; ia_modelo?: string },
  ) => (await h().patch(`/superadmin/tenants/${id}`, payload)).data,
  applyTemplate: async (id: string, kit: string) =>
    (await h().post(`/superadmin/tenants/${id}/plantilla/${encodeURIComponent(kit)}`, {}, { timeout: 300000 })).data,
  adminTemplates: async (): Promise<Template[]> => (await h().get('/superadmin/templates')).data,
  adminPlans: async (): Promise<PlanInfo[]> => (await h().get('/superadmin/plans')).data,
  upsertPlan: async (p: Partial<PlanInfo> & { code: string; name: string; price_month_cents: number }) =>
    (await h().post('/superadmin/plans', p)).data,
  syncPlanStripe: async (code: string) => (await h().post(`/superadmin/plans/${encodeURIComponent(code)}/stripe`)).data,
  presets: async (): Promise<LlmPreset[]> => (await h().get('/superadmin/llm/presets')).data,
  providers: async (): Promise<LlmProviderInfo[]> => (await h().get('/superadmin/llm/providers')).data,
  upsertProvider: async (p: LlmProviderInfo & { api_key?: string }) => (await h().post('/superadmin/llm/providers', p)).data,
  deleteProvider: async (slug: string): Promise<void> => {
    await h().delete(`/superadmin/llm/providers/${encodeURIComponent(slug)}`);
  },
  pingProvider: async (slug: string, model?: string): Promise<Record<string, unknown>> =>
    (await h().post(`/superadmin/llm/providers/${encodeURIComponent(slug)}/probar`, {}, { params: { model }, timeout: 120000 }))
      .data,
  remoteModels: async (slug: string): Promise<string[]> => {
    const data = (await h().get(`/superadmin/llm/providers/${encodeURIComponent(slug)}/modelos-remotos`)).data;
    return Array.isArray(data) ? data : data.models ?? data.modelos ?? [];
  },
};

export function formatEuros(cents: number, currency = 'EUR'): string {
  return new Intl.NumberFormat('es-ES', { style: 'currency', currency, maximumFractionDigits: 0 }).format(cents / 100);
}

export function formatTokens(n: number | null | undefined): string {
  if (n == null) return 'Ilimitado';
  if (n >= 1_000_000) return `${(n / 1_000_000).toLocaleString('es-ES', { maximumFractionDigits: 1 })} M`;
  if (n >= 1_000) return `${Math.round(n / 1_000).toLocaleString('es-ES')} mil`;
  return n.toLocaleString('es-ES');
}

export const TENANT_STATUS_LABEL: Record<string, string> = {
  trial: 'En prueba',
  active: 'Activa',
  past_due: 'Pago pendiente',
  suspended: 'Suspendida',
  cancelled: 'Cancelada',
  pending_payment: 'Pendiente de pago',
};

// ── tareas programadas ──
export interface ScheduledTask {
  agente: string;
  agente_nombre: string;
  agente_activo: boolean;
  id: string;
  cron: string;
  cuando: string;
  zona: string;
  tarea: string;
  activa: boolean;
  proxima: string | null;
  ultima: string | null;
  estado: string | null;
  error: string | null;
  consulta: string | null;
  /** CWP 5.0: cron (programada) · cola (cola continua) · evento (evento MCP) */
  tipo?: 'cron' | 'cola' | 'evento';
  cada_min?: number | null;
  evento?: { mcp: string; tool: string; args?: Record<string, unknown> } | null;
}

export const scheduledApi = {
  list: async (): Promise<ScheduledTask[]> => (await apiService.http.get('/programadas')).data.tareas,
  create: async (
    agente: string,
    cron: string | null,
    tarea: string,
    extra: { cada_min?: number; evento?: { mcp: string; tool: string; args?: Record<string, unknown> } } = {},
  ): Promise<ScheduledTask> => (await apiService.http.post('/programadas', { agente, cron, tarea, ...extra })).data,
  update: async (t: ScheduledTask, patch: { activa?: boolean; cron?: string; tarea?: string }): Promise<ScheduledTask> =>
    (await apiService.http.patch(`/programadas/${encodeURIComponent(t.agente)}/${encodeURIComponent(t.id)}`, patch)).data,
  remove: async (t: ScheduledTask): Promise<void> => {
    await apiService.http.delete(`/programadas/${encodeURIComponent(t.agente)}/${encodeURIComponent(t.id)}`);
  },
  runNow: async (t: ScheduledTask): Promise<{ mensaje: string }> =>
    (await apiService.http.post(`/programadas/${encodeURIComponent(t.agente)}/${encodeURIComponent(t.id)}/ejecutar`)).data,
};

// ── expedientes (orquestación) ──
export interface CaseStepInfo {
  id: string;
  padre: string | null;
  nivel: number;
  tipo: 'agente' | 'persona';
  asignado: string;
  encargo: string;
  entregable: string | null;
  pedido_por: string | null;
  estado: string;
  resultado: string | null;
  error: string | null;
  intentos: number;
  consulta: string | null;
  revision: boolean;
  revisor: string | null;
  decision: string | null;
  nota: string | null;
  creado: string | null;
  inicio: string | null;
  fin: string | null;
  plazo: string | null;
  expediente: string;
  codigo?: string;
  titulo?: string;
  accion?: 'revisar' | 'atender';
}

export interface CaseEventInfo {
  id: string;
  tipo: string;
  actor: string;
  actor_tipo: string;
  texto: string | null;
  paso: string | null;
  fecha: string | null;
}

export interface CaseInfo {
  id: string;
  codigo: string;
  titulo: string;
  descripcion: string | null;
  estado: string;
  prioridad: string;
  origen: string;
  origen_ref: string | null;
  responsable: string | null;
  responsable_id: string | null;
  tokens: number;
  presupuesto: number | null;
  resultado: string | null;
  creado: string | null;
  actualizado: string | null;
  cerrado: string | null;
  plazo: string | null;
  pasos_total: number;
  pasos_abiertos: number;
  en_revision: number;
  pasos?: CaseStepInfo[];
  eventos?: CaseEventInfo[];
}

export interface CaseDestination {
  tipo: 'agente' | 'puesto';
  ref: string;
  codigo: string;
  nombre: string;
  descripcion?: string;
  personas?: string[];
  con_usuario?: boolean;
}

export interface ReviewMetric {
  agente: string;
  slug: string | null;
  revisados: number;
  aprobados: number;
  corregidos: number;
  devueltos: number;
  rechazados: number;
  aceptacion: number | null;
  revision: string | null;
}

const ch = () => apiService.http;

export const casesApi = {
  list: async (scope: 'abiertos' | 'cerrados' | 'todos' | 'mios'): Promise<CaseInfo[]> =>
    (await ch().get('/expedientes', { params: { scope } })).data.expedientes,
  queue: async (): Promise<CaseStepInfo[]> => (await ch().get('/expedientes/bandeja')).data.pendiente,
  metrics: async (): Promise<ReviewMetric[]> => (await ch().get('/expedientes/metricas')).data.agentes,
  destinations: async (): Promise<CaseDestination[]> => (await ch().get('/expedientes/destinos')).data.destinos,
  get: async (id: string): Promise<CaseInfo> => (await ch().get(`/expedientes/${id}`)).data,
  create: async (p: {
    titulo: string;
    descripcion?: string;
    destino: string;
    encargo: string;
    entregable?: string;
    prioridad?: string;
  }): Promise<CaseInfo> => (await ch().post('/expedientes', p)).data,
  addStep: async (id: string, p: { destino: string; encargo: string; entregable?: string; padre?: string | null }): Promise<CaseInfo> =>
    (await ch().post(`/expedientes/${id}/pasos`, p)).data,
  complete: async (stepId: string, resultado: string, completado = true): Promise<CaseInfo> =>
    (await ch().post(`/expedientes/pasos/${stepId}/completar`, { resultado, completado })).data,
  review: async (
    stepId: string,
    decision: 'aprobado' | 'corregido' | 'devuelto' | 'rechazado',
    nota?: string,
    resultado?: string,
  ): Promise<CaseInfo> => (await ch().post(`/expedientes/pasos/${stepId}/revisar`, { decision, nota, resultado })).data,
  comment: async (id: string, texto: string): Promise<CaseInfo> => (await ch().post(`/expedientes/${id}/comentarios`, { texto })).data,
  close: async (id: string, resultado?: string, cancelar = false): Promise<CaseInfo> =>
    (await ch().post(`/expedientes/${id}/cerrar`, { resultado, cancelar })).data,
};

export const CASE_STATUS: Record<string, { label: string; color: 'default' | 'success' | 'error' | 'info' | 'warning' }> = {
  abierto: { label: 'Abierto', color: 'default' },
  en_curso: { label: 'En curso', color: 'info' },
  esperando: { label: 'Necesita a una persona', color: 'warning' },
  resuelto: { label: 'Resuelto', color: 'success' },
  cancelado: { label: 'Cancelado', color: 'default' },
};

export const STEP_STATUS: Record<string, { label: string; color: 'default' | 'success' | 'error' | 'info' | 'warning' }> = {
  pendiente: { label: 'Pendiente', color: 'default' },
  en_curso: { label: 'Trabajando', color: 'info' },
  esperando: { label: 'Esperando delegados', color: 'info' },
  en_revision: { label: 'En revisión', color: 'warning' },
  hecho: { label: 'Hecho', color: 'success' },
  rechazado: { label: 'No se pudo', color: 'error' },
  cancelado: { label: 'Cancelado', color: 'default' },
};

export interface LlmSub {
  id: string; proveedor: string; nombre: string; tiene_clave: boolean;
  base_url: string | null; modelos: string[]; prioridad: number;
  activa: boolean; tope_mensual_cents: number | null;
}
export interface LlmSubIn {
  proveedor: string; nombre: string; api_key?: string | null; base_url?: string | null;
  modelos?: string[]; prioridad?: number; activa?: boolean; tope_mensual_cents?: number | null;
}
export interface TenantBranding { logo: string | null; color: string | null }
