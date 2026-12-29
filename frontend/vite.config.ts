import tailwindcss from '@tailwindcss/vite'
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'

const MARINE = '#17294d'

export default defineConfig({
  build: { target: 'es2022' },
  plugins: [
    vue(),
    tailwindcss(),
    VitePWA({
      // L'application propose la mise à jour au lieu de se recharger au milieu d'une saisie.
      registerType: 'prompt',
      manifest: {
        name: 'MaGouvernante',
        short_name: 'Gouvernante',
        description: 'Ménage, vérification des chambres et signalements',
        lang: 'fr',
        start_url: '/',
        scope: '/',
        display: 'standalone',
        theme_color: MARINE,
        background_color: MARINE,
        icons: [
          { src: '/icons/icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: '/icons/icon-512.png', sizes: '512x512', type: 'image/png' },
          { src: '/icons/icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      workbox: {
        globPatterns: ['**/*.{js,css,html,png,woff2}'],
        navigateFallback: '/index.html',
        // L'API n'est jamais servie depuis le cache : c'est l'application qui gère le hors-ligne.
        navigateFallbackDenylist: [/^\/api\//],
      },
    }),
  ],
  server: {
    port: 5173,
    proxy: { '/api': process.env.API_URL ?? 'http://127.0.0.1:8000' },
  },
})
