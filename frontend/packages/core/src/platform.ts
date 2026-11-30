// Platform adapter: the only place web and mobile differ at runtime.
// apps/web uses browser APIs; apps/mobile plugs in Capacitor (secure-ish storage,
// haptics, keep-awake, native browser for external links).
export interface Platform {
  kind: 'web' | 'ios' | 'android'
  storage: {
    get(key: string): Promise<string | null>
    set(key: string, value: string): Promise<void>
    remove(key: string): Promise<void>
  }
  haptic(kind?: 'light' | 'success' | 'warning'): void
  keepAwake(on: boolean): Promise<void>
  openExternal(url: string): void
  /** Heavy WebGL effects (background blur/replace) — off on low-end phones. */
  supportsHeavyVideoEffects(): boolean
  /** Speech-to-text for practice tools (Comtor lab, self-intro, drills). */
  stt: SpeechToText
  /** Daily practice reminder. Returns false where unsupported (plain web). */
  scheduleDailyReminder(hour: number, minute: number, title: string, body: string): Promise<boolean>
}

export interface SpeechToText {
  available(): Promise<boolean>
  /** onPartial: running transcript; onSpeechStart: first sound (→ latency). */
  start(lang: string, onPartial: (text: string) => void, onSpeechStart: () => void): Promise<void>
  /** Stops and resolves with the final transcript. */
  stop(): Promise<string>
}

// ---------------------------------------------------------------- Web Speech API (Chrome/Edge/Safari)
const SR: any = typeof window !== 'undefined' ? (window as any).SpeechRecognition ?? (window as any).webkitSpeechRecognition : undefined
export function webSpeechToText(): SpeechToText {
  let rec: any = null
  let finalText = ''
  let interim = ''
  let resolveStop: ((t: string) => void) | null = null
  return {
    available: async () => !!SR,
    async start(lang, onPartial, onSpeechStart) {
      if (!SR) throw new Error('Speech recognition is not supported in this browser')
      finalText = ''; interim = ''
      rec = new SR()
      rec.lang = lang
      rec.continuous = true
      rec.interimResults = true
      let started = false
      rec.onresult = (e: any) => {
        if (!started) { started = true; onSpeechStart() }
        interim = ''
        for (let i = e.resultIndex; i < e.results.length; i++) {
          const r = e.results[i]
          if (r.isFinal) finalText += r[0].transcript + ' '
          else interim += r[0].transcript
        }
        onPartial((finalText + interim).trim())
      }
      rec.onspeechstart = () => { if (!started) { started = true; onSpeechStart() } }
      rec.onend = () => { resolveStop?.((finalText + interim).trim()); resolveStop = null }
      rec.start()
    },
    stop() {
      return new Promise((resolve) => {
        if (!rec) return resolve('')
        resolveStop = resolve
        rec.stop()
        rec = null
      })
    },
  }
}

/** Text-to-speech for listening practice (on-device voices; quality varies by OS). */
export function speak(text: string, lang: string, rate = 1): Promise<void> {
  return new Promise((resolve) => {
    if (!('speechSynthesis' in window)) return resolve()
    window.speechSynthesis.cancel()
    const u = new SpeechSynthesisUtterance(text)
    u.lang = lang
    u.rate = rate
    const voice = window.speechSynthesis.getVoices().find((v) => v.lang.toLowerCase().startsWith(lang.slice(0, 2).toLowerCase()))
    if (voice) u.voice = voice
    u.onend = () => resolve()
    u.onerror = () => resolve()
    window.speechSynthesis.speak(u)
  })
}

export const webPlatform: Platform = {
  kind: 'web',
  storage: {
    get: async (k) => localStorage.getItem(k),
    set: async (k, v) => localStorage.setItem(k, v),
    remove: async (k) => localStorage.removeItem(k),
  },
  haptic: () => {},
  keepAwake: async (on) => {
    // Screen Wake Lock API where available (Chrome/Edge/Safari 16.4+).
    try {
      if (on && 'wakeLock' in navigator) wakeLock = await (navigator as any).wakeLock.request('screen')
      else { await wakeLock?.release(); wakeLock = null }
    } catch { /* not critical */ }
  },
  openExternal: (url) => window.open(url, '_blank', 'noopener'),
  supportsHeavyVideoEffects: () => true,
  stt: webSpeechToText(),
  scheduleDailyReminder: async () => false,
}
let wakeLock: { release(): Promise<void> } | null = null

let current: Platform = webPlatform
export const setPlatform = (p: Platform) => { current = p }
export const platform = (): Platform => current
