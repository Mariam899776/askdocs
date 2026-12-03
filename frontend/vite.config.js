import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// `vite build`            -> ../backend/static   (served by FastAPI, uses the server API)
// `vite build --mode demo` -> dist-demo          (browser-only demo for GitHub Pages, no server)
export default defineConfig(({ mode }) => ({
  plugins: [react()],
  base: './',
  build: mode === 'demo' ? { outDir: 'dist-demo', emptyOutDir: true, target: 'es2017' } : { outDir: '../backend/static', emptyOutDir: true },
  server: { proxy: { '/api': 'http://localhost:8000' } },
}))
