import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Vendor splitting: stable third-party code gets its own long-lived cached
// chunks, separate from app/route chunks (see React.lazy routes in App.tsx).
// 'charts' (recharts + d3) is only imported by lazy route chunks, so it is
// downloaded only when a chart page is first opened.
function manualChunks(id: string): string | undefined {
  if (!id.includes('node_modules')) return undefined
  if (/node_modules\/(recharts|d3-[^/]+|victory-vendor|internmap|robust-predicates|delaunator|tiny-invariant|decimal\.js-light|eventemitter3|lodash|react-smooth|recharts-scale)\//.test(id)) return 'charts'
  if (/node_modules\/(react-router|react-router-dom|@remix-run\/router)\//.test(id)) return 'router'
  if (/node_modules\/(react|react-dom|scheduler)\//.test(id)) return 'react'
  if (id.includes('node_modules/@tanstack/')) return 'query'
  if (id.includes('node_modules/lucide-react/')) return 'icons'
  return undefined
}

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': { target: 'http://localhost:8000', changeOrigin: true, ws: true },
      '/health': { target: 'http://localhost:8000', changeOrigin: true },
    },
  },
  build: {
    rollupOptions: { output: { manualChunks } },
  },
  test: { environment: 'jsdom', setupFiles: ['./src/test-setup.ts'], globals: true },
} as Parameters<typeof defineConfig>[0])
