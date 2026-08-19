import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Proxies /api requests to the FastAPI backend during local dev
// (run `uvicorn backend.main:app --reload --port 8000` from the project root).
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': 'http://localhost:8000'
    }
  }
})
