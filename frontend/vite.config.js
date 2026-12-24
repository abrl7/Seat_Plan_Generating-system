import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    // Send /api requests to FastAPI. The browser then sees one address,
    // so we don't need CORS settings while developing.
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
})
