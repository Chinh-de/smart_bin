import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// npm run dev: web ở :5173, gọi API sang Flask (server/app.py) ở :5000
// npm run build: xuất ra server/static/, Flask phục vụ luôn (không cần Node khi chạy)
const flask = process.env.SMARTBIN_API ?? 'http://127.0.0.1:5000'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: { outDir: '../server/static', emptyOutDir: true },
  server: {
    host: true,
    proxy: { '/api': flask, '/stream': flask, '/uploads': flask },
  },
})
