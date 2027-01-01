import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

// Vite passes /api on to the FastAPI backend. The browser sees a single origin, so there is
// no CORS to configure.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  const target = env.VITE_API_TARGET || 'http://localhost:8000';
  const proxy = { '/api': { target, changeOrigin: true } };

  return {
    plugins: [react()],
    server: {
      port: 5173,
      proxy,
      // Docker on Windows does not report file changes
      watch: env.VITE_POLLING ? { usePolling: true, interval: 300 } : undefined,
    },
    preview: { port: 4173, proxy },
  };
});
