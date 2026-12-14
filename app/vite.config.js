import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'

// The Android APK (Capacitor) carries every file inside the app itself, so it must not use the
// offline service worker: an old service worker would keep serving old pages after an update.
// The GitHub workflow builds the APK with CAPACITOR_BUILD=1.
const apk = process.env.CAPACITOR_BUILD === '1'

export default defineConfig({
  plugins: [
    react(),
    !apk && VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['favicon.png', 'logo.webp', 'icons/apple-touch-icon.png'],
      manifest: {
        id: '/',
        name: 'Laundry on Wheels',
        short_name: 'Laundry',
        description: 'Laundry pickup and delivery in Nairobi and Kiambu. Book, pay by M-Pesa and track your order.',
        theme_color: '#0b2a6f',
        background_color: '#e6f6fe',
        display: 'standalone',
        orientation: 'portrait',
        start_url: '/',
        scope: '/',
        icons: [
          { src: '/icons/icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: '/icons/icon-512.png', sizes: '512x512', type: 'image/png' },
          { src: '/icons/icon-512-maskable.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      workbox: {
        // Cache the app shell only. API calls (orders, payments) always go to the network.
        navigateFallback: '/index.html',
        globPatterns: ['**/*.{js,css,html,png,svg,webp}'],
        runtimeCaching: [],
      },
    }),
  ],
})
