import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import path from 'node:path';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  const proxyTarget = process.env.VITE_PROXY_TARGET || env.VITE_PROXY_TARGET || 'http://127.0.0.1:8003';

  return {
    plugins: [react(), tailwindcss()],
    resolve: {
      alias: { '@': path.resolve(__dirname, './src') },
    },
    build: {
      rollupOptions: {
        output: {
          // Vendors estables en chunks propios: se cachean entre despliegues
          // (su hash no cambia con cada build) y el entry queda solo con código app.
          manualChunks: {
            'vendor-react': ['react', 'react-dom', 'react-router-dom'],
            'vendor-mui': ['@mui/material', '@emotion/react', '@emotion/styled'],
            'vendor-icons': ['@phosphor-icons/react'],
          },
        },
      },
    },
    test: {
      environment: 'node',
      include: ['src/**/*.test.ts'],
    },
    server: {
      host: '0.0.0.0',
      port: 5179,
      // Docker en Windows no propaga eventos del filesystem al contenedor; sin polling no hay HMR.
      watch: {
        usePolling: true,
        interval: 1000,
      },
      proxy: {
        '/collab': {
          target: process.env.VITE_COLLAB_TARGET || env.VITE_COLLAB_TARGET || 'ws://127.0.0.1:1234',
          ws: true,
        },
        '/onlyoffice': {
          target: process.env.VITE_ONLYOFFICE_TARGET || env.VITE_ONLYOFFICE_TARGET || 'http://127.0.0.1:8090',
          ws: true,
          rewrite: (p) => p.replace(/^\/onlyoffice/, ''),
          headers: { 'X-Forwarded-Prefix': '/onlyoffice' },
        },
        '/api': {
          target: proxyTarget,
          changeOrigin: true,
          // Conserva el host original (empresa por subdominio) al pasar por el proxy.
          xfwd: true,
          secure: false,
          timeout: 300_000,
          proxyTimeout: 300_000,
          configure: (proxy) => {
            proxy.on('proxyRes', (proxyRes, _req, res) => {
              const type = String(proxyRes.headers['content-type'] ?? '');
              if (!type.includes('text/event-stream')) return;
              proxyRes.headers['cache-control'] = 'no-cache, no-transform';
              proxyRes.headers['x-accel-buffering'] = 'no';
              res.setHeader('Cache-Control', 'no-cache, no-transform');
              res.setHeader('X-Accel-Buffering', 'no');
              res.setHeader('Connection', 'keep-alive');
            });
          },
        },
      },
    },
  };
});
