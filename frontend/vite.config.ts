import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'

// https://vite.dev/config/
export default defineConfig({
  server: {
    port: process.env.PORT ? Number(process.env.PORT) : 5173,
  },
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      manifest: {
        name: 'Receitas',
        short_name: 'Receitas',
        description: 'Livro de receitas da cozinha, com avaliações, comentários e favoritos',
        theme_color: '#B5522A',
        background_color: '#FBF4EC',
        display: 'standalone',
        // TODO: adicionar icon-192.png e icon-512.png em public/ antes de instalar como PWA de verdade
        icons: [],
      },
    }),
  ],
})
