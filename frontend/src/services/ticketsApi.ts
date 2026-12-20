/** CWP10 · Tickets: seguimiento de trabajo entre equipos, personas y agentes. */
import { apiService } from './api';

const http = () => apiService.http;

export interface TicketEstado {
  id: string;
  nombre: string;
  grupo: 'abierto' | 'pausa' | 'hecho' | 'cancelado';
}

export interface TicketWorkflow {
  estados: TicketEstado[];
  transiciones: { desde: string; hacia: string }[];
  estado_inicial: string;
}

export interface TicketSprint {
  id: string;
  nombre: string;
  objetivo: string | null;
  estado: 'futuro' | 'activo' | 'cerrado';
  inicio: string | null;
  fin: string | null;
}

export interface TicketAutomation {
  id: string;
  nombre: string;
  trigger: string;
  condiciones: Record<string, unknown>[];
  acciones: Record<string, unknown>[];
  match: 'todas' | 'cualquiera';
  cada_min: number | null;
  ultima_corrida: string | null;
  activa: boolean;
  creado: string | null;
}

export interface TicketQueue {
  id: string;
  nombre: string;
  filtros: Record<string, unknown>;
  orden: number;
  sistema: boolean;
}

export interface TicketGroupMember {
  id: string;
  tipo: 'usuario' | 'agente';
  ref: string;
  nombre: string;
  skills: string[];
  max_abiertos: number | null;
}

export interface TicketGroup {
  id: string;
  nombre: string;
  estrategia: string;
  miembros: TicketGroupMember[];
}

export interface TicketCatalogs {
  categorias: Record<string, string[]>;
  servicios: string[];
  canales: string[];
  impactos: string[];
  urgencias: string[];
  causas_raiz: string[];
  codigos_resolucion: string[];
  motivos_reapertura: string[];
}

export interface TicketProject {
  id: string;
  clave: string;
  nombre: string;
  descripcion: string | null;
  responsable: string | null;
  workflow: TicketWorkflow;
  activo: boolean;
  tickets: number;
  por_estado: Record<string, number>;
  sprints: TicketSprint[];
  automatismos: TicketAutomation[];
  catalogos?: TicketCatalogs;
  ventana_reapertura_dias?: number;
  creado: string | null;
}

export interface TicketComment {
  id: string;
  autor: string;
  texto: string;
  fecha: string | null;
  tipo: 'agente' | 'persona';
  interna?: boolean;
}

export interface TicketEventInfo {
  id: string;
  tipo: string;
  actor: string;
  actor_tipo: string;
  campo: string | null;
  antes: string | null;
  despues: string | null;
  texto: string | null;
  fecha: string | null;
}

export interface TicketAttachmentInfo {
  id: string;
  nombre: string;
  content_type: string | null;
  bytes: number;
  autor: string;
  fecha: string | null;
}

export interface SlaClock {
  objetivo_min: number;
  objetivo_inicial_min: number | null;
  limite: string | null;
  cumplido_en: string | null;
  consumido_min: number;
  pct: number;
  estado: 'en_curso' | 'aviso' | 'escalado' | 'incumplido' | 'cumplido';
}

export interface SlaStatus {
  respuesta: SlaClock | null;
  resolucion: SlaClock | null;
  pausado: boolean;
  pausa_natural_seg: number;
  incumplimiento_causa: string | null;
  calendario: string | null;
  politica: string | null;
}

export interface TicketLinkInfo {
  id: string;
  tipo: string;
  direccion: 'hacia' | 'desde';
  ticket: { id: string; codigo: string; titulo: string; estado: string } | null;
}

export interface TicketTimeEntryInfo {
  id: string;
  minutos: number;
  nota: string | null;
  actor: string;
  centro_coste: string | null;
  fecha: string | null;
}

export interface TicketInfo {
  id: string;
  codigo: string;
  proyecto: string;
  proyecto_id: string;
  tipo: string;
  titulo: string;
  descripcion: string | null;
  estado: string;
  estado_grupo: string;
  prioridad: string;
  puntos: number | null;
  etiquetas: string[];
  asignado: string | null;
  asignado_tipo: 'agente' | 'usuario' | null;
  asignado_agente_id: string | null;
  asignado_usuario_id: string | null;
  informador: string | null;
  sprint_id: string | null;
  epica: string | null;
  padre?: string | null;
  plazo: string | null;
  origen: string;
  ref_externa: string | null;
  creado: string | null;
  actualizado: string | null;
  resuelto: string | null;
  cerrado?: string | null;
  adjuntos: number;
  comentarios: number;
  // estructurados y dimensiones
  categoria?: string | null;
  subcategoria?: string | null;
  servicio?: string | null;
  canal?: string | null;
  impacto?: string | null;
  urgencia?: string | null;
  causa_raiz?: string | null;
  codigo_resolucion?: string | null;
  cliente?: string | null;
  proveedor?: string | null;
  ubicacion?: string | null;
  centro_coste?: string | null;
  // hitos y reaperturas
  primera_respuesta?: string | null;
  primera_asignacion?: string | null;
  reaperturas?: number;
  motivo_reapertura?: string | null;
  modo_reapertura?: string | null;
  pausa_seg?: number;
  csat?: { puntuacion: number; comentario: string | null; fecha: string | null } | null;
  sla?: SlaStatus;
  vinculos?: TicketLinkInfo[];
  imputaciones?: TicketTimeEntryInfo[];
  comentarios_detalle?: TicketComment[];
  historial?: TicketEventInfo[];
  adjuntos_detalle?: TicketAttachmentInfo[];
}

export interface BoardColumn {
  id: string;
  nombre: string;
  grupo: string;
  tickets: TicketInfo[];
}

export interface BoardView {
  proyecto: TicketProject;
  sprint_activo: TicketSprint | null;
  columnas: BoardColumn[];
}

export interface TicketDestination {
  tipo: 'agente' | 'usuario';
  ref: string;
  nombre: string;
  descripcion: string;
}

export interface TicketCreatePayload {
  proyecto: string;
  titulo: string;
  descripcion?: string;
  tipo?: string;
  prioridad?: string;
  asignado?: string;
  puntos?: number;
  etiquetas?: string[];
  sprint_id?: string;
  padre?: string;
  categoria?: string;
  subcategoria?: string;
  servicio?: string;
  canal?: string;
  impacto?: string;
  urgencia?: string;
  cliente?: string;
  proveedor?: string;
  ubicacion?: string;
  centro_coste?: string;
}

export interface TicketCalendar {
  id: string;
  nombre: string;
  zona: string;
  horario: { dias: Record<string, { desde: string; hasta: string }[]>; festivos: string[] };
  creado: string | null;
}

export interface TicketSlaPolicy {
  id: string;
  proyecto: string | null;
  proyecto_id: string | null;
  prioridad: string;
  servicio: string | null;
  cliente: string | null;
  calendario_id: string | null;
  calendario: string | null;
  respuesta_min: number | null;
  resolucion_min: number | null;
  aviso_pct: number;
  escalado_pct: number;
  activa: boolean;
  creada: string | null;
}

export interface MetricsSummary {
  generado: string;
  volumen: { total: number; vivos: number; resueltos: number; sin_asignar: number };
  tiempos: Record<string, { n: number; media?: number; p50?: number; p90?: number; p95?: number }>;
  tiempo_por_estado_seg: Record<string, number>;
  reaperturas: {
    tickets_reabiertos: number; total_reaperturas: number; tasa: number | null;
    por_motivo: Record<string, number>; por_origen: Record<string, number>;
  };
  fcr: { n: number; tasa: number | null };
  reasignaciones: { media_por_ticket: number; total: number };
  escalados_sla: number;
  sla: {
    respuesta: { evaluados: number; cumplidos: number; incumplidos: number; cumplimiento_pct: number | null };
    resolucion: { evaluados: number; cumplidos: number; incumplidos: number; cumplimiento_pct: number | null };
    por_prioridad: Record<string, { evaluados: number; cumplidos: number; cumplimiento_pct: number }>;
    por_servicio: Record<string, { evaluados: number; cumplidos: number; cumplimiento_pct: number }>;
    por_cliente: Record<string, { evaluados: number; cumplidos: number; cumplimiento_pct: number }>;
  };
  esfuerzo: { minutos_por_actor: Record<string, number>; minutos_por_centro_coste: Record<string, number>; total_min: number };
  interacciones_media: number;
  csat: { respuestas: number; media: number | null; tasa_respuesta_pct: number | null; distribucion: Record<string, number> };
  pausa_media_seg: number;
}

export interface MetricsFlow {
  granularidad: string;
  serie: { periodo: string; creados: number; resueltos: number; ratio: number | null }[];
  por_canal: Record<string, number>;
  por_categoria: Record<string, number>;
  por_dia_semana: Record<string, number>;
  por_hora: Record<string, number>;
}

export interface MetricsAging {
  abiertos: number;
  tramos: Record<string, number>;
  sin_asignar: TicketInfo[];
  sin_actualizar: TicketInfo[];
  en_pausa: TicketInfo[];
  por_prioridad: Record<string, number>;
  por_estado: Record<string, number>;
  sla_en_riesgo: TicketInfo[];
}

export interface MetricsQuality {
  tickets: number;
  sin_categoria: number;
  sin_servicio: number;
  resueltos_sin_codigo: number;
  reclasificados_tarde: number;
  pausas_anomalas_24h: number;
  cerrados_sin_csat: number;
}

export interface MetricsProductivity {
  por_persona_o_agente: Record<string, {
    resueltos: number; ttr_mediana_h: number | null; ttr_p90_h: number | null;
    frt_mediana_h: number | null; reaperturas: number; minutos_imputados: number;
    csat_media: number | null;
  }>;
}

export interface MetricsMapa {
  total: number;
  origenes: { id: string; nombre: string; total: number }[];
  proyectos: { id: string; key: string; nombre: string;
    equipo: string | null; equipo_color: string | null;
    total: number; vivos: number }[];
  equipos: { id: string; nombre: string; color: string; total: number }[];
  responsables: { id: string; nombre: string;
    tipo: 'agente' | 'persona' | 'sin_asignar';
    equipo: string | null; total: number }[];
  flujos: {
    nacimiento: { desde: string; hasta: string; n: number }[];
    destino: { desde: string; hasta: string; n: number }[];
  };
  traspasos: { desde: string; hasta: string; n: number }[];
  entre_proyectos: { desde: string; hasta: string; n: number;
    tipos: Record<string, number> }[];
}

export const ticketsApi = {
  meta: async () => (await http().get('/tickets/meta')).data,
  destinations: async (): Promise<TicketDestination[]> =>
    (await http().get('/tickets/destinos')).data.destinos,

  projects: async (): Promise<TicketProject[]> =>
    (await http().get('/tickets/proyectos')).data.proyectos,
  getProject: async (ref: string): Promise<TicketProject> =>
    (await http().get(`/tickets/proyectos/${ref}`)).data,
  createProject: async (p: { clave: string; nombre: string; descripcion?: string }): Promise<TicketProject> =>
    (await http().post('/tickets/proyectos', p)).data,
  updateProject: async (ref: string, p: Record<string, unknown>): Promise<TicketProject> =>
    (await http().patch(`/tickets/proyectos/${ref}`, p)).data,

  board: async (proyecto: string): Promise<BoardView> =>
    (await http().get(`/tickets/tablero/${proyecto}`)).data,

  list: async (params?: {
    proyecto?: string; scope?: string; sprint?: string; estado?: string;
    texto?: string; mios?: boolean; limite?: number;
  }): Promise<TicketInfo[]> =>
    (await http().get('/tickets', { params })).data.tickets,
  get: async (id: string): Promise<TicketInfo> =>
    (await http().get(`/tickets/${id}`)).data,
  create: async (p: TicketCreatePayload): Promise<TicketInfo> =>
    (await http().post('/tickets', p)).data,
  update: async (id: string, p: Partial<{
    titulo: string; descripcion: string; tipo: string; prioridad: string;
    puntos: number | null; etiquetas: string[]; sprint_id: string | null;
    categoria: string | null; subcategoria: string | null; servicio: string | null;
    canal: string | null; impacto: string | null; urgencia: string | null;
    causa_raiz: string | null; codigo_resolucion: string | null;
    cliente: string | null; proveedor: string | null; ubicacion: string | null;
    centro_coste: string | null;
  }>): Promise<TicketInfo> => (await http().patch(`/tickets/${id}`, p)).data,
  transition: async (id: string, estado: string, opts?: {
    nota?: string; resolucion?: string; causa?: string; motivo?: string; modo?: string;
  }): Promise<TicketInfo> =>
    (await http().post(`/tickets/${id}/transicion`, { estado, ...opts })).data,
  assign: async (id: string, destino: string | null): Promise<TicketInfo> =>
    (await http().post(`/tickets/${id}/asignar`, { destino })).data,
  comment: async (id: string, texto: string, interna = false): Promise<TicketInfo> =>
    (await http().post(`/tickets/${id}/comentarios`, { texto, interna })).data,

  link: async (id: string, destino: string, tipo: string): Promise<TicketInfo> =>
    (await http().post(`/tickets/${id}/vinculos`, { destino, tipo })).data,
  unlink: async (id: string, linkId: string): Promise<void> =>
    http().delete(`/tickets/${id}/vinculos/${linkId}`),
  recurrence: async (id: string): Promise<TicketInfo> =>
    (await http().post(`/tickets/${id}/recurrencia`, {})).data,

  addTimeEntry: async (id: string, p: { minutos: number; nota?: string; centro_coste?: string }):
    Promise<{ id: string; minutos: number }> =>
    (await http().post(`/tickets/${id}/imputaciones`, p)).data,
  deleteTimeEntry: async (id: string, entryId: string): Promise<void> =>
    http().delete(`/tickets/${id}/imputaciones/${entryId}`),

  rateCsat: async (id: string, puntuacion: number, comentario?: string): Promise<TicketInfo> =>
    (await http().post(`/tickets/${id}/csat`, { puntuacion, comentario })).data,

  calendars: async (): Promise<TicketCalendar[]> =>
    (await http().get('/tickets/calendarios')).data.calendarios,
  createCalendar: async (p: { nombre: string; zona?: string; horario?: object }): Promise<TicketCalendar> =>
    (await http().post('/tickets/calendarios', p)).data,
  deleteCalendar: async (id: string): Promise<void> =>
    http().delete(`/tickets/calendarios/${id}`),

  policies: async (proyecto?: string): Promise<TicketSlaPolicy[]> =>
    (await http().get('/tickets/politicas-sla', { params: proyecto ? { proyecto } : {} })).data.politicas,
  createPolicy: async (p: {
    prioridad: string; proyecto?: string; servicio?: string; cliente?: string;
    calendario_id?: string; respuesta_min?: number; resolucion_min?: number;
    aviso_pct?: number; escalado_pct?: number;
  }): Promise<TicketSlaPolicy> => (await http().post('/tickets/politicas-sla', p)).data,
  updatePolicy: async (id: string, p: Record<string, unknown>): Promise<TicketSlaPolicy> =>
    (await http().patch(`/tickets/politicas-sla/${id}`, p)).data,
  deletePolicy: async (id: string): Promise<void> =>
    http().delete(`/tickets/politicas-sla/${id}`),

  metricsSummary: async (params?: { proyecto?: string; desde?: string; hasta?: string }): Promise<MetricsSummary> =>
    (await http().get('/tickets/metricas/resumen', { params })).data,
  metricsFlow: async (params?: { proyecto?: string; desde?: string; hasta?: string; granularidad?: string }): Promise<MetricsFlow> =>
    (await http().get('/tickets/metricas/flujo', { params })).data,
  metricsAging: async (params?: { proyecto?: string }): Promise<MetricsAging> =>
    (await http().get('/tickets/metricas/backlog', { params })).data,
  metricsQuality: async (params?: { proyecto?: string }): Promise<MetricsQuality> =>
    (await http().get('/tickets/metricas/calidad', { params })).data,
  metricsProductivity: async (params?: { proyecto?: string; desde?: string; hasta?: string }): Promise<MetricsProductivity> =>
    (await http().get('/tickets/metricas/productividad', { params })).data,
  metricsMapa: async (params?: { proyecto?: string; desde?: string; hasta?: string }): Promise<MetricsMapa> =>
    (await http().get('/tickets/metricas/mapa', { params })).data,

  /** Descarga CSV con auth Bearer (blob → object URL). */
  downloadCsv: async (kind: 'tickets' | 'eventos', params?: { proyecto?: string; desde?: string; hasta?: string }) => {
    const res = await http().get(`/tickets/export/${kind}.csv`, { params, responseType: 'blob' });
    const url = URL.createObjectURL(res.data);
    const a = document.createElement('a');
    a.href = url;
    a.download = `ticket_${kind}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  },

  createSprint: async (proyecto: string, p: { nombre: string; objetivo?: string; inicio?: string; fin?: string }): Promise<TicketSprint> =>
    (await http().post(`/tickets/proyectos/${proyecto}/sprints`, p)).data,
  startSprint: async (id: string): Promise<TicketSprint> =>
    (await http().post(`/tickets/sprints/${id}/activar`)).data,
  closeSprint: async (id: string): Promise<TicketSprint> =>
    (await http().post(`/tickets/sprints/${id}/cerrar`)).data,

  createAutomation: async (proyecto: string, p: {
    nombre: string; trigger: string; condiciones?: object[]; acciones?: object[];
    match?: string; cada_min?: number | null;
  }): Promise<TicketAutomation> =>
    (await http().post(`/tickets/proyectos/${proyecto}/automatismos`, p)).data,
  updateAutomation: async (id: string, p: {
    nombre: string; trigger: string; condiciones?: object[]; acciones?: object[];
    match?: string; cada_min?: number | null;
  }): Promise<TicketAutomation> =>
    (await http().patch(`/tickets/automatismos/${id}`, p)).data,
  toggleAutomation: async (id: string): Promise<TicketAutomation> =>
    (await http().post(`/tickets/automatismos/${id}/toggle`)).data,
  deleteAutomation: async (id: string): Promise<void> =>
    http().delete(`/tickets/automatismos/${id}`),

  queues: async (proyecto: string): Promise<TicketQueue[]> =>
    (await http().get(`/tickets/proyectos/${proyecto}/colas`)).data,
  createQueue: async (proyecto: string, p: { nombre: string; filtros?: Record<string, unknown>; orden?: number }): Promise<TicketQueue> =>
    (await http().post(`/tickets/proyectos/${proyecto}/colas`, p)).data,
  updateQueue: async (id: string, p: { nombre: string; filtros?: Record<string, unknown>; orden?: number }): Promise<TicketQueue> =>
    (await http().patch(`/tickets/colas/${id}`, p)).data,
  deleteQueue: async (id: string): Promise<void> =>
    http().delete(`/tickets/colas/${id}`),
  queueTickets: async (id: string): Promise<{ cola: TicketQueue; total: number; items: TicketInfo[] }> =>
    (await http().get(`/tickets/colas/${id}/tickets`)).data,

  groups: async (proyecto: string): Promise<TicketGroup[]> =>
    (await http().get(`/tickets/proyectos/${proyecto}/equipos`)).data,
  createGroup: async (proyecto: string, p: { nombre: string; estrategia?: string; miembros?: object[] }): Promise<TicketGroup> =>
    (await http().post(`/tickets/proyectos/${proyecto}/equipos`, p)).data,
  updateGroup: async (id: string, p: { nombre: string; estrategia?: string; miembros?: object[] }): Promise<TicketGroup> =>
    (await http().patch(`/tickets/equipos/${id}`, p)).data,
  deleteGroup: async (id: string): Promise<void> =>
    http().delete(`/tickets/equipos/${id}`),

  uploadAttachment: async (id: string, file: File): Promise<{ id: string; nombre: string; bytes: number }> => {
    const fd = new FormData();
    fd.append('fichero', file);
    return (await http().post(`/tickets/${id}/adjuntos`, fd)).data;
  },
  attachmentUrl: (attachmentId: string) => `/api/tickets/adjuntos/${attachmentId}/descargar`,
};
