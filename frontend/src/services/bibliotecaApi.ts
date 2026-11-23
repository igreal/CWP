import { apiService } from './api';

const http = () => apiService.http;

export interface BibliotecaEntry {
  nombre: string;
  ruta: string;
  tipo: 'carpeta' | 'fichero';
  ext: string;
  size_bytes: number;
  mtime: string;
}

export interface BibliotecaList {
  ruta: string;
  migas: { nombre: string; ruta: string }[];
  entradas: BibliotecaEntry[];
}

export const bibliotecaApi = {
  list: async (ruta = ''): Promise<BibliotecaList> =>
    (await http().get('/biblioteca', { params: { ruta } })).data,
  downloadUrl: (ruta: string, inline = false) =>
    `/api/biblioteca/descargar?ruta=${encodeURIComponent(ruta)}${inline ? '&inline=1' : ''}`,
  upload: async (ruta: string, file: File): Promise<BibliotecaEntry> => {
    const fd = new FormData();
    fd.append('ruta', ruta);
    fd.append('fichero', file);
    return (await http().post('/biblioteca/subir', fd)).data;
  },
  mkdir: async (ruta: string, nombre: string): Promise<BibliotecaEntry> =>
    (await http().post('/biblioteca/carpeta', { ruta, nombre })).data,
  remove: async (ruta: string): Promise<void> => {
    await http().delete('/biblioteca', { params: { ruta } });
  },
};
