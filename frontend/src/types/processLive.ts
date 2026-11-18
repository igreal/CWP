/** Procesos en vivo: estado de ejecución sobre el mapa (GET /org/processes/{id}/live). */

export type LiveFase = 'bloqueado' | 'en_ejecucion' | 'pendiente' | 'hecho' | 'descartado';
export type LiveStepState = 'bloqueado' | 'en_ejecucion' | 'pendiente' | 'hecho' | 'inactivo';

export interface LiveLink {
  tipo: 'ciclo' | 'mensaje' | 'aviso' | 'consulta' | 'programada' | 'expediente';
  id: string;
  codigo?: string;
}

export interface LiveActivity {
  agente: string;
  tipo: string;
  fase: LiveFase;
  titulo: string;
  desde: string | null;
  refs: string[];
  enlace: LiveLink | null;
  motivo: string | null;
  espera_persona: boolean;
  paso?: string | null;
}

export interface LiveBlock {
  origen: string;
  titulo: string;
  motivo: string | null;
  desde: string | null;
  enlace: LiveLink | null;
  refs: string[];
  espera_persona: boolean;
}

export interface LiveStep {
  estado: LiveStepState;
  contadores: {
    ejecutadas: number;
    en_ejecucion: number;
    pendientes: number;
    bloqueadas: number;
    instancias: number;
    instancias_pasadas: number;
  };
  agente: { slug: string; nombre: string | null; estado: string | null; sonny?: string | null; tokens_hoy: number; ultima_actividad: string | null } | null;
  instancias: string[];
  bloqueos: LiveBlock[];
  actividad: LiveActivity[];
}

export interface LiveInstance {
  ref: string;
  titulo: string;
  estado: string | null;
  paso: string | null;
  fase: LiveFase;
  motivo: string | null;
  responsable: string | null;
  actualizado: string | null;
  horas_sin_cambio: number | null;
  fecha: string | null;
  fuente: 'seguimiento' | 'actividad';
}

export interface ProcessLive {
  proceso: string;
  generado: string;
  ventana_dias: number;
  seguimiento: { configurado: boolean; fuente?: string; ok?: boolean; error?: string | null; leido?: string; total?: number };
  pasos: Record<string, LiveStep>;
  carriles: Record<string, { actor: string | null; agente_estado: string | null; agente_sonny?: string | null }>;
  instancias: LiveInstance[];
  totales: {
    instancias_activas: number;
    en_ejecucion: number;
    pendientes: number;
    bloqueadas: number;
    bloqueos: number;
    ejecutadas: number;
    terminadas_ventana: number;
    cuello_de_botella: string | null;
    agentes_trabajando: number;
    agentes_esperando_persona: number;
  };
}
