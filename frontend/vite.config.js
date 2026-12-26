import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Đọc biến môi trường VITE_* từ thư mục gốc dự án (chứa file .env chung)
export default defineConfig({
  plugins: [react()],
  envDir: '..',
  server: {
    host: 'localhost',
    port: 5173,
    strictPort: true,
  },
})
