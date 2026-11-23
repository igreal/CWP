import { apiService } from './api';

const http = () => apiService.http;

export interface CwpDocument {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  sha256: string;
  ambito: 'general' | 'departamento';
  department_id: string | null;
  origen: 'persona' | 'agente';
  autor: string;
  created_at: string;
}

export interface CwpAdjunto {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  origen: 'persona' | 'agente';
  agente: string;
  sesion_id: string;
  sesion: string;
  created_at: string;
  download_url: string;
}

export const documentsApi = {
  list: async (ambito?: 'general' | 'departamento'): Promise<{ documentos: CwpDocument[]; department_id: string | null }> =>
    (await http().get('/documentos', { params: ambito ? { ambito } : {} })).data,
  adjuntos: async (origen?: 'agente' | 'persona'): Promise<{ adjuntos: CwpAdjunto[] }> =>
    (await http().get('/documentos/adjuntos', { params: origen ? { origen } : {} })).data,
  upload: async (file: File, ambito: 'general' | 'departamento'): Promise<CwpDocument> => {
    const fd = new FormData();
    fd.append('fichero', file);
    fd.append('ambito', ambito);
    return (await http().post('/documentos', fd)).data;
  },
  downloadUrl: (id: string) => `/api/documentos/${id}/download`,
  remove: async (id: string): Promise<void> => { await http().delete(`/documentos/${id}`); },
};
