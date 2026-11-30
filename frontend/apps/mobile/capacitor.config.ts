import type { CapacitorConfig } from '@capacitor/cli'

const config: CapacitorConfig = {
  appId: 'vn.interviewiq.app',
  appName: 'InterviewIQ',
  webDir: 'dist',
  // Android serves the app from https://localhost (secure context → getUserMedia works).
  server: { androidScheme: 'https' },
  plugins: {
    Keyboard: { resize: 'body', resizeOnFullScreen: true },
    StatusBar: { style: 'LIGHT', backgroundColor: '#FFFFFF' },
  },
  ios: { contentInset: 'never' },
}

export default config
