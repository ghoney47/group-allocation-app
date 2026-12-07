import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // Listen on the wifi network too, so friends can open the share link on their phones.
    host: true,
    // The Python API (server/app.py) runs on :8000 during development.
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
})
