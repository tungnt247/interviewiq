// Capacitor implementation of the shared Platform adapter.
import { Capacitor } from '@capacitor/core'
import { Preferences } from '@capacitor/preferences'
import { Haptics, ImpactStyle, NotificationType } from '@capacitor/haptics'
import { Browser } from '@capacitor/browser'
import { KeepAwake } from '@capacitor-community/keep-awake'
import { SpeechRecognition } from '@capacitor-community/speech-recognition'
import { LocalNotifications } from '@capacitor/local-notifications'
import { webPlatform, type Platform, type SpeechToText } from '@iq/core/platform'

// Native STT (Android SpeechRecognizer / iOS SFSpeechRecognizer): WebViews lack Web Speech.
function nativeSpeechToText(): SpeechToText {
  let last = ''
  return {
    available: async () => (await SpeechRecognition.available()).available,
    async start(lang, onPartial, onSpeechStart) {
      last = ''
      const perm = await SpeechRecognition.requestPermissions()
      if (perm.speechRecognition !== 'granted') throw new Error('Microphone / speech permission denied')
      await SpeechRecognition.removeAllListeners()
      let started = false
      await SpeechRecognition.addListener('partialResults', ({ matches }) => {
        if (!started) { started = true; onSpeechStart() }
        last = matches?.[0] ?? last
        onPartial(last)
      })
      await SpeechRecognition.start({ language: lang, partialResults: true, popup: false })
    },
    async stop() {
      await SpeechRecognition.stop()
      await SpeechRecognition.removeAllListeners()
      return last
    },
  }
}

const native = Capacitor.isNativePlatform()
const kind = Capacitor.getPlatform() as 'web' | 'ios' | 'android'

export const capacitorPlatform: Platform = !native ? { ...webPlatform } : {
  kind,
  // NOTE: Preferences = SharedPreferences / UserDefaults (not encrypted). For production,
  // store the refresh token with a Keychain/Keystore plugin (e.g. capacitor-secure-storage).
  storage: {
    get: async (key) => (await Preferences.get({ key })).value,
    set: (key, value) => Preferences.set({ key, value }),
    remove: (key) => Preferences.remove({ key }),
  },
  haptic: (k = 'light') => {
    if (k === 'light') void Haptics.impact({ style: ImpactStyle.Light })
    else void Haptics.notification({ type: k === 'success' ? NotificationType.Success : NotificationType.Warning })
  },
  keepAwake: async (on) => { await (on ? KeepAwake.keepAwake() : KeepAwake.allowSleep()) },
  // In-app browser (SFSafariViewController / Custom Tabs) for roadmap.sh etc.
  openExternal: (url) => void Browser.open({ url, presentationStyle: 'popover' }),
  stt: nativeSpeechToText(),
  scheduleDailyReminder: async (hour, minute, title, body) => {
    const perm = await LocalNotifications.requestPermissions()
    if (perm.display !== 'granted') return false
    await LocalNotifications.cancel({ notifications: [{ id: 1001 }] })
    await LocalNotifications.schedule({ notifications: [{ id: 1001, title, body, schedule: { on: { hour, minute }, repeats: true, allowWhileIdle: true } }] })
    return true
  },
  supportsHeavyVideoEffects: () => {
    // MediaPipe segmentation in a WebView is heavy: enable only on capable Android devices.
    if (kind === 'ios') return false
    const mem = (navigator as any).deviceMemory ?? 2
    return mem >= 4 && (navigator.hardwareConcurrency ?? 2) >= 6
  },
}
