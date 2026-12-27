import { fileURLToPath } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

const api = 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  // In development the page and the API have different addresses. On AWS, FastAPI serves both.
  server: { proxy: { '/access': api, '/check': api, '/help': api, '/runs': api, '/sample': api } },
  test: {
    environment: 'jsdom', setupFiles: './src/test-setup.ts',
    // The longest tests take 2 seconds, and more than the usual limit of 5 on a busy computer.
    testTimeout: 30_000, maxWorkers: 2,
  },
})
