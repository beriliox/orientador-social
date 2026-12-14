/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Solo para el servidor de desarrollo (servicio "frontend-dev" de compose.yml): las peticiones van al servicio "frontend"
const interfaz = 'http://frontend:8080'

export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/consultas': interfaz, '/historiales': interfaz, '/historial': interfaz, '/fuentes': interfaz } },
  test: { globals: true, environment: 'jsdom', setupFiles: './src/tests/setup.ts' },
})
