/**
 * CWP 3.0 Spider · cliente de Descubrimiento (/api/descubrimiento) y Transformación (/api/transformacion).
 */
import { apiService } from './api';

const http = () => apiService.http;
const D = '/descubrimiento';
const T = '/transformacion';

export type Clase = 'entregable' | 'coordinacion' | 'produccion' | 'estado' | 'ruido';

export interface SpiderSource {
  id: string;
  tipo: string;
  tipo_nombre: string;
  nombre: string;
  config: Record<string, unknown>;
  estado: string;
  elementos: number;
  error: string | null;
  sincronizada: string | null;
}

export interface QualityClass {
  etiquetas: number;
  predichas: number;
  precision: number | null;
  cobertura: number | null;
}

export interface Quality {
  etiquetas: number;
  minimo: number;
  umbral: number;
  por_clase: Record<string, QualityClass>;
  exactitud: number | null;
  puerta_activa: boolean;
  supera_puerta: boolean;
  motivo: string | null;
}

export interface ProcessSummary {
  clave: string;
  codigo: string | null;
  nombre: string;
  documentado: boolean;
  casos: number;
  casos_mes: number;
  variantes: number;
  fitness: number | null;
  lead_time_p50_s: number;
  registro_oficial_p50_s: number | null;
}

export interface Campaign {
  id: string;
  nombre: string;
  descripcion: string | null;
  estado: string;
  nivel_contenido: string;
  en_ejecucion: boolean;
  fuentes: SpiderSource[];
  contadores: Record<string, number | null>;
  por_clase: Record<string, number>;
  calidad: Quality | null;
  tokens: number;
  presupuesto_tokens: number;
  arrancada: string | null;
  sincronizada: string | null;
  analizada: string | null;
  pendiente_legal: string[];
  expediente_id: string | null;
  alcance?: Record<string, unknown>;
  legal?: Record<string, unknown>;
  modelo?: Record<string, unknown>;
  clasificacion?: Record<string, unknown>;
  procesos?: ProcessSummary[];
}

export interface Artifact {
  id: string;
  tipo: string;
  titulo: string | null;
  ruta: string | null;
  mime: string | null;
  ubicacion: string | null;
  versiones: number;
  editores: number;
  externo: boolean;
  claves: string[];
  clase: Clase | null;
  clase_auto: Clase | null;
  confianza: number | null;
  metodo: string | null;
  evidencias: string[];
  senales: Record<string, unknown>;
  ruido: string | null;
  primera_vez: string | null;
}

export interface StepAnalysis {
  key: string;
  nombre: string;
  tipo: string;
  observado_pct: number;
  omitido_pct: number;
  fuera_de_sistema_pct: number;
  retrabajo_pct: number;
  espera_p50_s: number;
  espera_p90_s: number;
  duracion_p50_s: number | null;
  casos_mes: number;
}

export interface Transition {
  de: string;
  a: string;
  n: number;
  espera_p50_s: number;
  espera_p90_s: number;
  calendario: string | null;
}

export interface ProcessAnalysis {
  proceso_id: string | null;
  proceso: string | null;
  codigo: string | null;
  grupo: string | null;
  casos: number;
  casos_mes: number;
  variantes: number;
  variante_principal_pct: number;
  lead_time_p50_s: number;
  lead_time_p90_s: number;
  traspasos_medios: number;
  transiciones: Transition[];
  colas: { puesto_id: string; n: number; actores: number; espera_p50_s: number; visible: boolean }[];
  herramientas_paralelas: { actividad: string; casos: number; pct: number }[];
  sistemas_oficiales: string[];
  fitness_media?: number;
  pasos?: StepAnalysis[];
  registro_oficial_p50_s?: number | null;
  sin_sistema_oficial_pct?: number;
  retrabajo_casos_pct?: number;
  actividades_sin_paso?: string[];
}

export interface ProcessDetail {
  analisis: ProcessAnalysis;
  oficial: {
    id: string;
    codigo: string;
    nombre: string;
    pasos: { key: string; nombre: string; tipo: string; dara: string | null; nivel_actual: number; nivel_objetivo: number }[];
  } | null;
  variantes: { id: string; actividades: string[]; casos: number; lead_time_p50_s: number; lead_time_p90_s: number }[];
}

export interface CaseRow {
  id: string;
  clave: string;
  inicio: string | null;
  duracion_s: number | null;
  eventos: number;
  actividades: string[];
  fitness: number | null;
  omitidos: string[] | null;
  fuera_de_sistema: string[] | null;
}

export interface TimelineActor {
  seudonimo: string;
  tipo: string;
  puesto: string | null;
  unidad: string | null;
  dominio: string | null;
}

export interface CaseTimeline {
  id: string;
  clave: string;
  proceso: { id: string; codigo: string; nombre: string } | null;
  grupo: string | null;
  inicio: string | null;
  fin: string | null;
  duracion: string;
  actividades: string[];
  conformidad: Record<string, unknown>;
  eventos: {
    id: string;
    ts: string;
    accion: string;
    actividad: string;
    sistema: string | null;
    paso: string | null;
    oficial: boolean | null;
    actor: TimelineActor | null;
    destinatarios: (TimelineActor | null)[];
    externo: boolean;
    anclado: boolean;
    artefacto: { id: string; tipo: string; titulo: string | null; clase: string | null } | null;
    meta: Record<string, string>;
  }[];
}

export interface Activity {
  id: string;
  nombre: string;
  sistema: string;
  proceso_id: string | null;
  paso: string | null;
  oficial: boolean;
  eventos: number;
  nombrada_por: string;
}

export interface Finding {
  id: string;
  tipo: string;
  titulo: string;
  descripcion: string | null;
  severidad: 'alta' | 'media' | 'baja';
  estado: string;
  proceso_id: string | null;
  grupo: string | null;
  paso: string | null;
  actividad: string | null;
  metricas: Record<string, unknown>;
  casos: number;
  evidencias: string[];
  creado_por: string;
}

export interface Factor {
  valor: number;
  explicacion: string;
}

export interface Opportunity {
  id: string;
  titulo: string;
  descripcion: string | null;
  patron: string;
  intervencion: string;
  puntuacion: number;
  factores: Record<string, Factor | number>;
  estado: string;
  proceso_id: string | null;
  pasos: string[];
  hallazgos: string[];
  motivo_descarte: string | null;
  campana_id: string;
}

export interface Proposal {
  id: string;
  codigo: string;
  titulo: string;
  intervencion: string;
  modo: string | null;
  estado: string;
  siguiente: string | null;
  flujo: string[];
  bloqueo: string | null;
  proceso_id: string | null;
  oportunidad_id: string | null;
  campana_id: string | null;
  agente_borrador: { slug: string; nombre: string; activo: boolean; estado: string } | null;
  kpis_base: Record<string, unknown>;
  kpis_objetivo: Record<string, unknown>;
  kpis_medidos: Record<string, unknown>;
  creada_por: string;
  creada: string | null;
  desplegada: string | null;
  payload?: Record<string, unknown>;
  historial?: { de?: string; a: string; por: string; en: string; nota?: string | null }[];
  nota?: string | null;
  evaluaciones?: {
    id: string;
    tipo: string;
    casos: number;
    aceptacion: number | null;
    veredicto: string | null;
    nota: string | null;
    metricas: Record<string, unknown>;
    creada: string | null;
  }[];
}

export interface UnitAgent {
  rol: string;
  nombre: string;
  mision: string;
  agente: { slug: string; activo: boolean } | null;
}

export interface Integration {
  proveedor: string;
  conectado: boolean;
  cuenta: string | null;
  secreto: string | null;
  actualizado: string | null;
}

export const spiderApi = {
  meta: async () => (await http().get(`${D}/meta`)).data,
  summary: async () => (await http().get(`${D}/resumen`)).data as {
    campanas: Campaign[];
    hallazgos_abiertos: number;
    oportunidades: number;
    propuestas_pendientes: number;
    permisos: { contenido: boolean; reidentificar: boolean };
  },
  campaign: async (id: string): Promise<Campaign> => (await http().get(`${D}/campanas/${id}`)).data,
  createCampaign: async (p: { name: string; description?: string; content_level: string; scope: Record<string, unknown>; legal: Record<string, unknown> }) =>
    (await http().post(`${D}/campanas`, p)).data as { id: string },
  patchCampaign: async (id: string, p: Record<string, unknown>) => (await http().patch(`${D}/campanas/${id}`, p)).data,
  deleteCampaign: async (id: string) => http().delete(`${D}/campanas/${id}`),
  addSource: async (id: string, p: { kind: string; name: string; config: Record<string, unknown> }) =>
    (await http().post(`${D}/campanas/${id}/fuentes`, p)).data,
  patchSource: async (id: string, p: Record<string, unknown>) => (await http().patch(`${D}/fuentes/${id}`, p)).data,
  deleteSource: async (id: string) => http().delete(`${D}/fuentes/${id}`),
  testSource: async (id: string) => (await http().post(`${D}/fuentes/${id}/probar`)).data as { ok: boolean; error?: string },
  start: async (id: string, continua = false) => (await http().post(`${D}/campanas/${id}/arrancar`, { continua })).data,
  pause: async (id: string) => (await http().post(`${D}/campanas/${id}/pausar`)).data,
  close: async (id: string) => (await http().post(`${D}/campanas/${id}/cerrar`)).data,
  run: async (id: string, sincronizar = true, usar_llm = true) =>
    (await http().post(`${D}/campanas/${id}/ejecutar`, { sincronizar, usar_llm })).data,
  labeling: async (id: string) => (await http().get(`${D}/campanas/${id}/etiquetado`)).data as { cola: Artifact[]; calidad: Quality },
  label: async (id: string, artefacto: string, clase: Clase) => (await http().post(`${D}/campanas/${id}/etiquetas`, { artefacto, clase })).data,
  retrain: async (id: string) => (await http().post(`${D}/campanas/${id}/reentrenar`)).data,
  rules: async (id: string) => (await http().get(`${D}/campanas/${id}/reglas`)).data as { yaml: string; personalizadas: boolean },
  saveRules: async (id: string, yaml: string) => (await http().put(`${D}/campanas/${id}/reglas`, { yaml })).data,
  artifacts: async (id: string, clase?: string, q?: string, offset = 0) =>
    (await http().get(`${D}/campanas/${id}/artefactos`, { params: { clase: clase || undefined, q: q || undefined, offset, limit: 50 } })).data as {
      total: number;
      artefactos: Artifact[];
    },
  process: async (id: string, clave: string): Promise<ProcessDetail> =>
    (await http().get(`${D}/campanas/${id}/procesos/${encodeURIComponent(clave)}`)).data,
  processCases: async (id: string, clave: string, variante?: string): Promise<CaseRow[]> =>
    (await http().get(`${D}/campanas/${id}/procesos/${encodeURIComponent(clave)}/casos`, { params: { variante, limit: 100 } })).data,
  caseTimeline: async (caseId: string): Promise<CaseTimeline> => (await http().get(`${D}/casos/${caseId}`)).data,
  activities: async (id: string, proceso?: string): Promise<Activity[]> =>
    (await http().get(`${D}/campanas/${id}/actividades`, { params: { proceso } })).data,
  patchActivity: async (id: string, p: { nombre?: string; paso?: string }) => (await http().patch(`${D}/actividades/${id}`, p)).data,
  findings: async (id: string, estado = 'abierto'): Promise<Finding[]> =>
    (await http().get(`${D}/campanas/${id}/hallazgos`, { params: { estado } })).data,
  patchFinding: async (id: string, estado: 'abierto' | 'descartado') => (await http().patch(`${D}/hallazgos/${id}`, { estado })).data,
  discoverProcess: async (id: string, grupo: string) => (await http().post(`${D}/campanas/${id}/procesos-descubiertos`, { grupo })).data,
  document: async (id: string, clave: string) => (await http().post(`${D}/campanas/${id}/documentar`, { clave })).data as { ruta: string },
  xesUrl: (id: string) => `/api${D}/campanas/${id}/xes`,
  integrations: async (): Promise<Integration[]> => (await http().get(`${D}/integraciones`)).data,
  saveIntegration: async (provider: string, data: Record<string, string>) => (await http().put(`${D}/integraciones/${provider}`, { data })).data,
  deleteIntegration: async (provider: string) => http().delete(`${D}/integraciones/${provider}`),
  unit: async (): Promise<UnitAgent[]> => (await http().get(`${D}/unidad`)).data,
  installUnit: async () => (await http().post(`${D}/unidad`)).data,
  demo: async () => (await http().post(`${D}/demo`, {}, { timeout: 180000 })).data as { campana_id: string },

  opportunities: async (campana?: string, estado?: string): Promise<Opportunity[]> =>
    (await http().get(`${T}/oportunidades`, { params: { campana, estado } })).data,
  patchOpportunity: async (id: string, estado: string, motivo?: string) => (await http().patch(`${T}/oportunidades/${id}`, { estado, motivo })).data,
  draft: async (id: string) => (await http().get(`${T}/oportunidades/${id}/borrador`)).data as Record<string, unknown>,
  catalog: async (q: string) => (await http().get(`${T}/catalogo`, { params: { q } })).data,
  proposals: async (estado?: string): Promise<Proposal[]> => (await http().get(`${T}/propuestas`, { params: { estado } })).data,
  proposal: async (id: string): Promise<Proposal> => (await http().get(`${T}/propuestas/${id}`)).data,
  createProposal: async (oportunidad: string, payload?: Record<string, unknown>) =>
    (await http().post(`${T}/propuestas`, { oportunidad, payload })).data as { id: string; codigo: string; bloqueo: string | null },
  updateProposal: async (id: string, payload: Record<string, unknown>) => (await http().put(`${T}/propuestas/${id}`, { payload })).data,
  diff: async (id: string) => (await http().get(`${T}/propuestas/${id}/diff`)).data,
  approve: async (id: string, nota?: string) => (await http().post(`${T}/propuestas/${id}/aprobar`, { nota })).data,
  advance: async (id: string, p: { a?: string; nota?: string; forzar?: boolean }) => (await http().post(`${T}/propuestas/${id}/avanzar`, p)).data,
  discard: async (id: string, motivo: string) => (await http().post(`${T}/propuestas/${id}/descartar`, { motivo })).data,
  replay: async (id: string, casos = 20) => (await http().post(`${T}/propuestas/${id}/replay`, { casos, segundo_plano: true })).data,
  shadow: async (id: string) => (await http().post(`${T}/propuestas/${id}/sombra`)).data,
  measure: async (id: string) => (await http().post(`${T}/propuestas/${id}/medir`)).data,
  impact: async (): Promise<Proposal[]> => (await http().get(`${T}/impacto`)).data,
};

// ─────────────────────────── utilidades de presentación ───────────────────────────

export const CLASS_LABEL: Record<string, string> = {
  entregable: 'Entregable',
  coordinacion: 'Coordinación',
  produccion: 'Producción',
  estado: 'Estado',
  ruido: 'Ruido',
};

export const CLASS_COLOR: Record<string, 'success' | 'warning' | 'info' | 'default' | 'secondary'> = {
  entregable: 'success',
  coordinacion: 'warning',
  produccion: 'info',
  estado: 'default',
  ruido: 'default',
};

export const CAMPAIGN_STATUS: Record<string, { label: string; color: 'default' | 'success' | 'warning' | 'info' | 'error' }> = {
  borrador: { label: 'Borrador', color: 'default' },
  en_curso: { label: 'En curso', color: 'success' },
  continua: { label: 'Continua', color: 'info' },
  pausada: { label: 'Pausada', color: 'warning' },
  cerrada: { label: 'Cerrada', color: 'default' },
};

export const PROPOSAL_STATUS: Record<string, string> = {
  propuesta: 'Propuesta',
  aprobada: 'Aprobada',
  replay: 'Replay',
  sombra: 'Sombra',
  hitl: 'HITL',
  hotl: 'HOTL',
  implantada: 'Implantada',
  medida: 'Medida',
  descartada: 'Descartada',
};

export const INTERVENTION_LABEL: Record<string, string> = {
  abandonar: 'Abandonar',
  redisenar: 'Rediseñar',
  automatizar: 'Automatizar',
  delegar: 'Delegar',
  mantener: 'Mantener',
};

export const FINDING_LABEL: Record<string, string> = {
  cuello: 'Cuello de botella',
  sombra: 'Fuera del sistema',
  registro_tardio: 'Registro tardío',
  desvio: 'Paso omitido',
  retrabajo: 'Retrabajo',
  handoff: 'Traspasos',
  herramienta_sombra: 'Registro paralelo',
  no_documentado: 'No documentado',
  regresion: 'Regresión',
};

export function duration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined) return '—';
  const s = Math.max(0, Math.round(seconds));
  if (s < 3600) return `${Math.max(1, Math.round(s / 60))} min`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ${String(Math.floor((s % 3600) / 60)).padStart(2, '0')} min`;
  return `${Math.floor(s / 86400)} d ${Math.floor((s % 86400) / 3600)} h`;
}

export function pct(x: number | null | undefined): string {
  if (x === null || x === undefined) return '—';
  return `${Math.round(x * 100)} %`;
}

export function when(iso: string | null | undefined): string {
  if (!iso) return '—';
  return new Date(iso).toLocaleString('es-ES', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });
}
