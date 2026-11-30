import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath } from 'node:url'

export default defineConfig({
  plugins: [vue()],
  resolve: { alias: { '@iq/core': fileURLToPath(new URL('../../packages/core/src', import.meta.url)) } },
  server: { port: 5174, strictPort: true },
  build: {
    rollupOptions: { output: { manualChunks: { livekit: ['livekit-client'], 'track-processors': ['@livekit/track-processors'], ionic: ['@ionic/vue'] } } },
  },
})
