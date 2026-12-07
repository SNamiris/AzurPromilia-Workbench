import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => ({
  plugins: [react(), tailwindcss()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: { '/api': loadEnv(mode, process.cwd()).VITE_API_TARGET || 'http://127.0.0.1:8000' },
  },
  build: { outDir: 'dist' },
}))
