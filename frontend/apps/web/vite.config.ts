import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath } from 'node:url'

export default defineConfig({
  plugins: [vue()],
  resolve: { alias: { '@iq/core': fileURLToPath(new URL('../../packages/core/src', import.meta.url)) } },
  server: { port: 5173, strictPort: true },
  build: {
    rollupOptions: {
      output: {
        // Keep the heavy realtime libs out of the first load (only the interview room needs them).
        manualChunks: { livekit: ['livekit-client'], 'track-processors': ['@livekit/track-processors'] },
      },
    },
  },
})
