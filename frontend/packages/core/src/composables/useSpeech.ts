// Speech-to-text for practice tools, via the platform adapter (Web Speech API on web,
// native recognizer on iOS/Android). Measures latency from a cue (e.g. end of the
// source audio) to the first sound and the speaking duration.
import { onBeforeUnmount, ref } from 'vue'
import { platform } from '@iq/core/platform'

const BCP47: Record<string, string> = { vi: 'vi-VN', en: 'en-US', ja: 'ja-JP', zh: 'zh-CN', ko: 'ko-KR' }
export const bcp47 = (lang: string) => BCP47[lang] ?? lang

export function useSpeech() {
  const supported = ref<boolean | null>(null)
  const listening = ref(false)
  const text = ref('')
  const error = ref('')
  const latencyMs = ref<number | null>(null)
  const durationMs = ref<number | null>(null)
  let cueAt: number | null = null
  let speechAt: number | null = null

  void platform().stt.available().then((ok) => { supported.value = ok })

  /** Mark "now" as the moment the user was cued to speak. */
  const cue = () => { cueAt = performance.now() }

  async function start(lang: string) {
    error.value = ''; text.value = ''; latencyMs.value = null; durationMs.value = null; speechAt = null
    cueAt ??= performance.now()
    try {
      listening.value = true
      await platform().stt.start(bcp47(lang), (t) => { text.value = t }, () => {
        speechAt = performance.now()
        latencyMs.value = Math.round(speechAt - (cueAt ?? speechAt))
      })
    } catch (e: any) { listening.value = false; error.value = e?.message ?? String(e) }
  }
  async function stop() {
    if (!listening.value) return text.value
    const final = await platform().stt.stop()
    listening.value = false
    if (final) text.value = final
    if (speechAt) durationMs.value = Math.round(performance.now() - speechAt)
    cueAt = null
    return text.value
  }
  onBeforeUnmount(() => { if (listening.value) void platform().stt.stop() })
  return { supported, listening, text, error, latencyMs, durationMs, cue, start, stop }
}
