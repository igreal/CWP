/** CWP10 · Sala de discusión: chat con el moderador + enjambre en el bus + documento. */
export interface SalaMember {
  slug: string;
  nombre: string;
  icono?: string | null;
  rol: string;
  activo: boolean;
}

export interface SalaRoom {
  id: string;
  session_id: string;
  titulo: string | null;
  status: 'abierta' | 'cerrada' | string;
  modo_edicion: 'propuestas' | 'libre' | string;
  canal: string;
  doc_artifact_id: string | null;
  moderador: string;
  miembros: SalaMember[];
  created_at: string | null;
  updated_at: string | null;
}

export interface SalaPresetMember {
  slug: string;
  nombre: string;
  icono?: string | null;
  rol: string;
  existe: boolean;
  enabled: boolean;
}

export interface SalaFeedDelivery {
  agente: string;
  nombre?: string | null;
  estado: string;
}

export interface SalaFeedItem {
  id: string;
  code: string;
  sender_kind: 'agente' | 'persona' | 'sistema' | string;
  sender_ref?: string | null;
  sender_label: string;
  kind: string;
  subject?: string | null;
  body: string;
  status: string;
  hilo: string;
  created_at: string | null;
  deliveries: SalaFeedDelivery[];
}
