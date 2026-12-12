/** CWP 3.2 · Mi inbox (panel de agentes y bandeja de avisos) y mensajería entre agentes. */
import { apiService } from './api';

const http = () => apiService.http;

// ─────────────────────────── panel de agentes ───────────────────────────

export type AgentPanelState = 'sin_saldo' | 'bloqueado' | 'esperando_persona' | 'terminado' | 'trabajando' | 'en_cola' | 'disponible' | 'pausado';

export interface AgentPanelItem {
  slug: string;
  nombre: string;
  icono?: string | null;
  /** Semilla de su Sonny (slug o slug#variante). */
  sonny?: string | null;
  activo: boolean;
  estado: AgentPanelState;
  /** Misión/descripción del agente (CWP 6.0: se muestra completa en la parrilla). */
  mision?: string | null;
  ejecutable: boolean;
  modo: string;
  ciclos_activos: number;
  esperando_persona: number;
  en_espera: number;
  encargos: number;
  encargos_trabajando: number;
  mensajes_en_cola: number;
  mensajes_procesando: number;
  /** Motivo del estado (sin saldo, bloqueo técnico o última tarea terminada). */
  motivo?: string | null;
  motivo_desde?: string | null;
  tokens_hoy: number;
  coste_hoy: number;
  ultima_actividad: string | null;
}

export interface AgentJob {
  tipo: 'ciclo' | 'expediente' | 'mensaje';
  id: string;
  agente: string;
  agente_nombre: string;
  icono?: string | null;
  sonny?: string | null;
  titulo: string;
  estado: string;
  estado_label: string;
  espera_persona: boolean;
  desde: string | null;
  reanuda?: string | null;
  modo_prueba?: boolean;
}

export interface AgentPanel {
  agentes: AgentPanelItem[];
  trabajos: AgentJob[];
  totales: {
    agentes: number;
    trabajando: number;
    esperando_persona: number;
    disponibles: number;
    pausados: number;
    coste_hoy: number;
    tokens_hoy: number;
  };
}

// ─────────────────────────── bandeja ───────────────────────────

export type NoticeKind = 'aviso' | 'problema' | 'duda' | 'fallo' | 'terminado' | 'accion' | 'respuesta';
export type NoticeFilter = 'todo' | 'sin_leer' | 'accion' | 'dudas' | 'problemas' | 'terminados' | 'archivados';

export interface NoticeLink {
  tipo: 'ciclo' | 'consulta' | 'expediente' | 'mensaje' | 'tarea' | 'ticket';
  id: string;
  hilo?: string;
}

export interface Notice {
  id: string;
  tipo: NoticeKind;
  severidad: 'info' | 'warning' | 'error' | 'success';
  icono: string;
  origen: 'agente' | 'sistema';
  titulo: string;
  cuerpo?: string | null;
  enlace?: NoticeLink | null;
  requiere_respuesta: boolean;
  respuesta?: string | null;
  respondido?: string | null;
  leido: boolean;
  archivado: boolean;
  resuelto: boolean;
  agente?: { slug: string; nombre: string; icono?: string | null } | null;
  correlation_id?: string | null;
  creado: string | null;
}

export interface NoticeCounts {
  total: number;
  sin_leer: number;
  accion: number;
  dudas: number;
  problemas: number;
  fallos_24h: number;
  terminados: number;
}

export const bandejaApi = {
  panel: async (): Promise<AgentPanel> => (await http().get('/bandeja/panel')).data,
  list: async (filtro: NoticeFilter = 'todo'): Promise<{ avisos: Notice[]; contadores: NoticeCounts }> =>
    (await http().get('/bandeja', { params: { filtro } })).data,
  counts: async (): Promise<NoticeCounts> => (await http().get('/bandeja/contadores')).data,
  mark: async (id: string, p: { leido?: boolean; archivado?: boolean }): Promise<Notice> =>
    (await http().patch(`/bandeja/${id}`, p)).data,
  markAllRead: async (): Promise<{ marcados: number }> => (await http().post('/bandeja/leer-todo')).data,
  reply: async (id: string, texto: string): Promise<{ aviso: Notice }> =>
    (await http().post(`/bandeja/${id}/responder`, { texto })).data,
};

// ─────────────────────────── mensajería ───────────────────────────

export type BusStatus =
  | 'pendiente_aprobacion'
  | 'retenido'
  | 'en_cola'
  | 'entregando'
  | 'entregado'
  | 'error'
  | 'cancelado'
  | 'caducado';

export interface BusDelivery {
  agente: string;
  nombre?: string;
  estado: 'pendiente' | 'procesado' | 'error';
  intentos?: number;
  en?: string | null;
  error?: string | null;
  sesion?: string | null;
  resultado?: string | null;
}

export interface BusHistoryEntry {
  accion: string;
  por: string;
  en: string;
  nota?: string;
  antes?: { cuerpo?: string; asunto?: string | null };
}

export interface BusMessage {
  id: string;
  codigo: string;
  canal: string | null;
  de: { tipo: 'agente' | 'persona' | 'sistema'; ref: string | null; nombre: string };
  para: string | null;
  tipo: string;
  asunto: string | null;
  extracto: string;
  hilo: string;
  en_respuesta_a: string | null;
  prioridad: 'baja' | 'normal' | 'alta';
  estado: BusStatus;
  retenido_por: string | null;
  saltos: number;
  entregas: BusDelivery[];
  creado: string | null;
  actualizado: string | null;
  entregado: string | null;
  caduca: string | null;
  cuerpo?: string;
  datos?: Record<string, unknown> | null;
  historial?: BusHistoryEntry[];
}

export interface BusChannel {
  id: string;
  slug: string;
  nombre: string;
  descripcion: string | null;
  suscriptores: string[];
  requiere_aprobacion: boolean;
  pausado: boolean;
  mensajes: number;
  abiertos: number;
  creado: string | null;
}

export interface BusSummary {
  por_estado: Record<string, number>;
  en_cola: number;
  pendientes_aprobacion: number;
  retenidos: number;
  errores: number;
  mensajes_24h: number;
  entregados_24h: number;
  hilos_24h: number;
  agentes_escuchando: string[];
  canales: number;
  redis: boolean;
  guardarrailes: Record<string, number>;
}

export interface BusAgent {
  slug: string;
  nombre: string;
  icono?: string | null;
  activo: boolean;
  mensajeria: boolean;
  canales: string[];
}

export interface BusMessageFilters {
  canal?: string;
  estado?: string;
  agente?: string;
  hilo?: string;
  q?: string;
  directos?: boolean;
  limit?: number;
}

export interface BusGraph {
  canales: { slug: string; nombre: string; miembros: string[]; pausado?: boolean }[];
  mensajes: { codigo: string; de: string | null; para: string | null; canal: string | null;
              estado: string; tipo: string; asunto: string; en: string }[];
}

export const busApi = {
  summary: async (): Promise<BusSummary> => (await http().get('/mensajeria/resumen')).data,
  graph: async (): Promise<BusGraph> => (await http().get('/mensajeria/grafo')).data,
  agents: async (): Promise<BusAgent[]> => (await http().get('/mensajeria/agentes')).data.agentes,
  channels: async (): Promise<BusChannel[]> => (await http().get('/mensajeria/canales')).data.canales,
  createChannel: async (p: {
    nombre: string;
    slug?: string;
    descripcion?: string;
    suscriptores: string[];
    requiere_aprobacion: boolean;
  }): Promise<BusChannel> => (await http().post('/mensajeria/canales', p)).data,
  updateChannel: async (
    slug: string,
    p: Partial<{ nombre: string; descripcion: string; suscriptores: string[]; requiere_aprobacion: boolean; pausado: boolean }>,
  ): Promise<BusChannel> => (await http().patch(`/mensajeria/canales/${slug}`, p)).data,
  deleteChannel: async (slug: string): Promise<void> => {
    await http().delete(`/mensajeria/canales/${slug}`);
  },
  messages: async (f: BusMessageFilters = {}): Promise<BusMessage[]> =>
    (await http().get('/mensajeria/mensajes', { params: f })).data.mensajes,
  message: async (ref: string): Promise<BusMessage> => (await http().get(`/mensajeria/mensajes/${ref}`)).data,
  thread: async (hilo: string): Promise<{ hilo: string; tokens: number; mensajes: BusMessage[] }> =>
    (await http().get(`/mensajeria/hilos/${hilo}`)).data,
  send: async (p: {
    destino?: string;
    canal?: string;
    mensaje: string;
    tipo: string;
    asunto?: string;
    prioridad?: string;
  }): Promise<BusMessage> => (await http().post('/mensajeria/mensajes', p)).data,
  action: async (ref: string, accion: 'aprobar' | 'retener' | 'liberar' | 'cancelar' | 'reintentar', nota?: string): Promise<BusMessage> =>
    (await http().post(`/mensajeria/mensajes/${ref}/${accion}`, accion === 'reintentar' ? undefined : { nota })).data,
  edit: async (ref: string, p: { mensaje?: string; asunto?: string }): Promise<BusMessage> =>
    (await http().patch(`/mensajeria/mensajes/${ref}`, p)).data,
};

export const BUS_STATUS: Record<BusStatus, { label: string; color: 'default' | 'success' | 'error' | 'info' | 'warning' }> = {
  pendiente_aprobacion: { label: 'Pendiente de aprobación', color: 'warning' },
  retenido: { label: 'Retenido', color: 'warning' },
  en_cola: { label: 'En cola', color: 'info' },
  entregando: { label: 'Entregando', color: 'info' },
  entregado: { label: 'Entregado', color: 'success' },
  error: { label: 'Error', color: 'error' },
  cancelado: { label: 'Cancelado', color: 'default' },
  caducado: { label: 'Caducado', color: 'default' },
};

export const BUS_KIND_LABEL: Record<string, string> = {
  instruccion: 'Instrucción',
  pregunta: 'Pregunta',
  respuesta: 'Respuesta',
  aviso: 'Aviso',
  evento: 'Evento',
};

export function noticeHref(link?: NoticeLink | null): string | null {
  if (!link) return null;
  switch (link.tipo) {
    case 'ciclo':
      return `/app/inbox/runs/${link.id}`;
    case 'consulta':
      return `/app/chats/${link.id}`;
    case 'expediente':
      return `/app/expedientes/${link.id}`;
    case 'mensaje':
      return `/app/mensajeria?m=${link.id}`;
    case 'tarea':
      return '/app/programadas';
    case 'ticket':
      return `/app/tickets/${link.id}`;
    default:
      return null;
  }
}

export function sinceLabel(iso?: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  const diff = Math.round((Date.now() - d.getTime()) / 1000);
  if (diff < -60) {
    const f = -diff;
    if (f < 3600) return `en ${Math.round(f / 60)} min`;
    if (f < 86400) return `en ${Math.round(f / 3600)} h`;
    return d.toLocaleDateString('es-ES', { day: '2-digit', month: 'short' });
  }
  const s = Math.max(0, diff);
  if (s < 60) return 'ahora';
  if (s < 3600) return `hace ${Math.round(s / 60)} min`;
  if (s < 86400) return `hace ${Math.round(s / 3600)} h`;
  return d.toLocaleDateString('es-ES', { day: '2-digit', month: 'short' });
}
