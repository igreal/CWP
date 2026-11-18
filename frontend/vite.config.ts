import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// En dev (npm run dev) el backend está en el host; en el contenedor (`vite preview`)
// se alcanza por el nombre del servicio compose. API_TARGET lo sobreescribe.
const devTarget = process.env.API_TARGET || 'http://localhost:8000';
const previewTarget = process.env.API_TARGET || 'http://backend:8000';
const proxied = ['/api', '/health'];

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5180,
    proxy: Object.fromEntries(proxied.map((p) => [p, { target: devTarget, changeOrigin: true }])),
  },
  preview: {
    port: 5180,
    proxy: Object.fromEntries(proxied.map((p) => [p, { target: previewTarget, changeOrigin: true }])),
  },
});
