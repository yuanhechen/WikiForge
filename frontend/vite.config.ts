import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/upload': 'http://localhost:8000',
      '/wiki': 'http://localhost:8000',
      '/search': 'http://localhost:8000',
      '/graph': 'http://localhost:8000',
      '/chat': 'http://localhost:8000',
      '/compile': 'http://localhost:8000',
      '/lint': 'http://localhost:8000',
      '/health': 'http://localhost:8000',
      '/settings': 'http://localhost:8000',
    },
  },
})
