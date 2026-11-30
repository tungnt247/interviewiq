// The AI interviewer's face in the call: illustrated avatar rendered locally, lip-synced to
// the agent's audio level (LiveKit participant.audioLevel), with idle blinking.
import { computed, onBeforeUnmount, ref, watch, type Ref } from 'vue'
import type { Participant } from 'livekit-client'
import { renderAvatarSvg } from '@iq/core/avatar/render'
import type { InterviewerAppearance } from '@iq/core/avatar/spec'

export function useInterviewerAvatar(appearance: Ref<InterviewerAppearance | null>, agent: Ref<Participant | null>) {
  const mouth = ref<0 | 1 | 2>(0)
  const blink = ref(false)
  let nextBlink = performance.now() + 3000

  const timer = window.setInterval(() => {
    const level = agent.value?.audioLevel ?? 0 // 0..1, updated by LiveKit ~every 100ms
    mouth.value = level > 0.25 ? 2 : level > 0.06 ? 1 : 0
    const now = performance.now()
    if (!blink.value && now > nextBlink) {
      blink.value = true
      window.setTimeout(() => { blink.value = false }, 130)
      nextBlink = now + 2500 + Math.random() * 3500
    }
  }, 80)
  onBeforeUnmount(() => window.clearInterval(timer))

  // 6 possible frames per appearance; cache them so speaking doesn't re-render SVG strings.
  const cache = new Map<string, string>()
  watch(appearance, () => cache.clear(), { deep: true })

  const svg = computed(() => {
    const a = appearance.value
    if (!a) return ''
    const key = `${mouth.value}${blink.value ? 1 : 0}`
    if (!cache.has(key)) {
      cache.set(key, renderAvatarSvg(a.avatar, { background: a.background, demeanor: a.demeanor, mouth: mouth.value, blink: blink.value, idPrefix: 'iv' }))
    }
    return cache.get(key)!
  })
  const speaking = computed(() => mouth.value > 0)
  return { svg, speaking }
}
