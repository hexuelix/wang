import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

// 开发时把 /api、/uploads 代理到后端；生产环境用 Nginx 做同样的转发
const target = process.env.API_TARGET || 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [vue()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: {
    port: 5180,
    host: true,
    proxy: { '/api': { target, changeOrigin: true }, '/uploads': { target, changeOrigin: true } },
  },
  build: { chunkSizeWarningLimit: 1500 },
})
