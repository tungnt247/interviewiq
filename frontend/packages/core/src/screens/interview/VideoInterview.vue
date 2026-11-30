<script setup lang="ts">
// Video / voice interview over LiveKit. Interviewer = lip-synced illustrated avatar;
// me = camera (touch-up, background), avatar, or audio only — changeable mid-call.
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, type Interview, type Interviewer, type Question, type Turn } from '@iq/core/api/client'
import { ai, type CodeSubmitOut } from '@iq/core/api/features'
import { DeliveryAnalyzer } from '@iq/core/delivery/analyzer'
import CodePanel from '@iq/core/components/CodePanel.vue'
import type { CandidateAppearance, InterviewerAppearance } from '@iq/core/avatar/spec'
import { useInterviewRoom } from '@iq/core/composables/useInterviewRoom'
import { useAppearanceStore } from '@iq/core/stores/appearance'
import { useNav } from '@iq/core/nav'
import { platform } from '@iq/core/platform'
import InterviewHeader from '@iq/core/screens/interview/InterviewHeader.vue'
import InterviewerAvatar from '@iq/core/components/InterviewerAvatar.vue'
import AvatarImg from '@iq/core/components/AvatarImg.vue'
import AppearanceEditor from '@iq/core/components/AppearanceEditor.vue'

const props = defineProps<{ interview: Interview & { turns: Turn[] }; total: number; persona: Interviewer | null; experts: Interviewer[]; questions: Question[] }>()
const { t, locale } = useI18n()
const nav = useNav()
const looks = useAppearanceStore()
const room = useInterviewRoom(props.interview.id)
const selfView = ref<HTMLVideoElement | null>(null)
const showLooks = ref(false)
const startedAt = ref<number | null>(props.interview.started_at ? Date.parse(props.interview.started_at) : null)
const finished = ref(!['created', 'live'].includes(props.interview.status))
const lang = computed(() => (locale.value === 'vi' ? 'vi' : 'en') as 'vi' | 'en')

// Questions asked so far ≈ distinct interviewer captions; good enough for the progress bar.
const asked = computed(() => Math.min(props.total, Math.max(1, room.captions.value.filter((c) => c.who === 'ai' && c.final).length)))
const lastCaption = computed(() => room.captions.value.at(-1))

// Panel: the tile shows whoever the agent says is speaking.
const panel = computed(() => (props.interview.panel ?? []).map((k) => props.experts.find((p) => p.key === k)).filter((p): p is Interviewer => !!p))
const current = computed(() => (room.speaker.value && props.experts.find((p) => p.key === room.speaker.value)) || props.persona)

// Delivery analytics: opt-in, on-device; only aggregates are posted at the end.
const deliveryConsent = ref(false)
let analyzer: DeliveryAnalyzer | null = null
async function flushDelivery() {
  if (!analyzer) return
  const a = analyzer; analyzer = null
  try { await ai.postDelivery(props.interview.id, await a.stop()) } catch { /* non-critical */ }
}

// Live coding: the current question comes from the persisted turns (the agent writes them).
const hasCoding = props.questions.some((q) => q.type === 'coding')
const currentQid = ref<string | null>(null)
const currentQ = computed(() => props.questions.find((q) => q.id === currentQid.value) ?? null)
const showCode = ref(false)
async function refreshCurrent() {
  if (!hasCoding) return
  const iv = await api.getInterview(props.interview.id).catch(() => null)
  currentQid.value = iv ? [...iv.turns].reverse().find((tu) => tu.role === 'interviewer' && tu.question_id)?.question_id ?? null : null
}
watch(() => room.captions.value.filter((c) => c.who === 'ai' && c.final).length, () => void refreshCurrent())
async function onCodeSubmitted(out: CodeSubmitOut) {
  showCode.value = false
  await room.sendData({ type: 'speak' }) // the agent voices the interviewer's reaction to the code
  if (out.done) finished.value = true
  void refreshCurrent()
}

async function join() {
  startedAt.value ??= Date.now()
  await room.join(selfView.value ?? undefined)
  await platform().keepAwake(true)
  if (deliveryConsent.value && room.state.value === 'live') {
    analyzer = new DeliveryAnalyzer(() => room.agentSpeaking.value)
    const cam = props.interview.mode === 'video' && myMode.value === 'camera' ? selfView.value : null
    void analyzer.start(cam, room.micTrack())
  }
  void refreshCurrent()
}
async function end() {
  if (!confirm(t('interview.endConfirm'))) return
  await flushDelivery()
  await room.leave(true)
  finished.value = true
}
watch(() => room.state.value, (s) => { if (s === 'ended') { finished.value = true; void flushDelivery(); void platform().keepAwake(false) } })
onBeforeUnmount(() => { void flushDelivery(); void platform().keepAwake(false) })

async function openLooks() {
  if (!looks.options) await looks.load()
  if (room.interviewerLook.value) looks.editInterviewer(props.interview.persona, room.interviewerLook.value)
  if (room.myLook.value) looks.candidate = structuredClone(room.myLook.value)
  showLooks.value = true
}
async function onLooks(p: { interviewer?: InterviewerAppearance; candidate?: CandidateAppearance }) {
  if (p.interviewer) await room.updateInterviewerLook(p.interviewer)
  if (p.candidate) await room.updateMyLook(p.candidate, selfView.value ?? undefined)
  showLooks.value = false
}
const myMode = computed(() => room.myLook.value?.video_mode ?? props.interview.candidate_appearance?.video_mode ?? 'camera')
</script>

<template>
  <div class="vi">
    <InterviewHeader dark :persona="persona" :look="room.interviewerLook.value ?? interview.interviewer_appearance" :asked="asked" :total="total"
                     :started-at="startedAt" :done="finished || room.state.value !== 'live'" @end="end" />

    <!-- pre-join -->
    <div v-if="room.state.value === 'idle' && !finished" class="prejoin">
      <AvatarImg :look="interview.interviewer_appearance" id="prejoin" class="prejoin-avatar" />
      <h2>{{ t('interview.joinTitle') }}</h2>
      <p v-if="interview.mode === 'video'" class="hint">{{ t('interview.permission') }}</p>
      <div v-if="panel.length > 1" class="panel-row">
        <span class="hint">{{ t('ai.panel.title') }}:</span>
        <span v-for="p in panel" :key="p.key" class="pm"><AvatarImg :look="p.appearance" :id="`pj-${p.key}`" round :size="28" /> {{ p.name }}</span>
      </div>
      <label class="consent" data-test="delivery-consent">
        <input v-model="deliveryConsent" type="checkbox" />
        <span><strong>{{ t('ai.delivery.consent') }}</strong><br /><small>{{ t('ai.delivery.consentHint') }}</small></span>
      </label>
      <button class="iq-btn iq-btn--primary iq-btn--lg" @click="join">{{ t('interview.join') }}</button>
    </div>

    <div v-else-if="room.state.value === 'connecting'" class="prejoin"><span class="iq-spinner" /> {{ t('interview.connecting') }}</div>

    <!-- in call -->
    <div v-show="room.state.value === 'live'" class="stage">
      <InterviewerAvatar class="main-tile" :svg="room.interviewerSvg.value" :name="current?.name" :title="current?.title" :speaking="room.agentSpeaking.value" />
      <div v-if="panel.length > 1" class="panel-strip">
        <span v-for="p in panel" :key="p.key" class="pm" :class="{ on: p.key === current?.key }"><AvatarImg :look="p.appearance" :id="`ps-${p.key}`" round :size="30" /> {{ p.name }}</span>
      </div>
      <div v-if="interview.mode === 'video' && myMode !== 'audio_only'" class="self"><video ref="selfView" autoplay muted playsinline /></div>
      <div v-if="lastCaption" class="caption" :class="lastCaption.who">
        <strong>{{ lastCaption.who === 'ai' ? current?.name : t('interview.you') }}:</strong> {{ lastCaption.text }}
      </div>
      <div class="controls">
        <button class="ctl" :class="{ off: !room.micEnabled.value }" @click="room.toggleMic()">{{ room.micEnabled.value ? '🎙' : '🔇' }}<span>{{ t('interview.mic') }}</span></button>
        <button v-if="currentQ?.type === 'coding'" class="ctl code" data-test="open-code" @click="showCode = true">⌨<span>{{ t('ai.code.editor') }}</span></button>
        <button v-if="interview.mode === 'video'" class="ctl" @click="openLooks">🎨<span>{{ t('interview.look') }}</span></button>
        <button class="ctl end" @click="end">✆<span>{{ t('interview.end') }}</span></button>
      </div>
    </div>

    <div v-if="finished" class="prejoin">
      <h2>{{ t('interview.done') }}</h2>
      <button class="iq-btn iq-btn--primary iq-btn--lg" @click="nav.results(interview.id)">{{ t('interview.seeResults') }} →</button>
    </div>
    <p v-if="room.error.value" class="iq-error err">{{ room.error.value }}</p>

    <div v-if="showCode && currentQ" class="drawer" @click.self="showCode = false">
      <CodePanel :interview-id="interview.id" :question="currentQ" class="drawer-body" @submitted="onCodeSubmitted" @close="showCode = false" />
    </div>

    <div v-if="showLooks" class="sheet" @click.self="showLooks = false">
      <div class="sheet-body iq-card">
        <button class="iq-btn iq-btn--ghost close" @click="showLooks = false">✕</button>
        <AppearanceEditor :lang="lang" initial-tab="candidate" @apply="onLooks" />
      </div>
    </div>
  </div>
</template>

<style scoped>
.vi { position: relative; display: flex; flex-direction: column; height: 100%; min-height: 0; background: #0B0D12; color: #fff; }
.prejoin { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 16px; padding: 24px; text-align: center; }
.prejoin-avatar { width: min(560px, 100%); box-shadow: 0 10px 40px rgb(0 0 0 / .5); }
.hint { color: #AEB6C7; }
.stage { position: relative; flex: 1; min-height: 0; display: flex; align-items: center; justify-content: center; padding: 16px; }
.main-tile { width: min(100%, calc((100vh - 220px) * 16 / 9)); }
.self { position: absolute; right: 24px; bottom: 96px; width: clamp(120px, 22vw, 260px); aspect-ratio: 16 / 9; border-radius: 12px; overflow: hidden; background: #222; box-shadow: 0 6px 24px rgb(0 0 0 / .5); border: 2px solid #2A2F3A; }
.self video { width: 100%; height: 100%; object-fit: cover; display: block; }
.caption { position: absolute; left: 50%; bottom: 96px; transform: translateX(-50%); max-width: min(760px, 90%); padding: 10px 16px; border-radius: 12px; background: rgb(0 0 0 / .65); font-size: 15px; line-height: 1.5; }
.controls { position: absolute; left: 0; right: 0; bottom: calc(16px + var(--iq-safe-bottom)); display: flex; justify-content: center; gap: 14px; }
.ctl { width: 64px; height: 64px; border-radius: 50%; border: 0; background: #262B36; color: #fff; font-size: 22px; cursor: pointer; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; }
.ctl span { font-size: 10px; color: #AEB6C7; }
.ctl.off { background: #4A2A2A; }
.ctl.end { background: var(--iq-danger); }
.ctl.end span { color: #fff; }
.err { padding: 12px 16px; }
.consent { display: flex; gap: 10px; align-items: flex-start; max-width: 460px; text-align: left; padding: 12px 14px; border-radius: 12px; background: #161A23; border: 1px solid #262B36; cursor: pointer; }
.consent small { color: #AEB6C7; }
.panel-row, .panel-strip { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; justify-content: center; }
.panel-strip { position: absolute; top: 16px; left: 50%; transform: translateX(-50%); }
.pm { display: inline-flex; gap: 6px; align-items: center; padding: 4px 10px 4px 4px; border-radius: 99px; background: rgb(0 0 0 / .45); font-size: 13px; }
.pm.on { outline: 2px solid var(--iq-accent); }
.ctl.code { background: var(--iq-primary); }
.drawer { position: fixed; inset: 0; z-index: 50; background: rgb(0 0 0 / .45); display: flex; justify-content: flex-end; }
.drawer-body { width: min(760px, 100%); }
.sheet { position: fixed; inset: 0; z-index: 50; background: rgb(0 0 0 / .5); display: grid; place-items: center; padding: 16px; color: var(--iq-text); }
.sheet-body { position: relative; width: min(1100px, 100%); max-height: 92vh; overflow: auto; }
.close { position: absolute; top: 8px; right: 8px; z-index: 1; }
@media (max-width: 760px) {
  .stage { padding: 8px; align-items: flex-start; }
  .main-tile { width: 100%; }
  .self { right: 12px; bottom: 100px; width: 34vw; aspect-ratio: 3 / 4; }
  .caption { bottom: 100px; left: 12px; right: calc(34vw + 24px); transform: none; max-width: none; font-size: 14px; }
  .sheet { padding: 0; place-items: end stretch; }
  .sheet-body { max-height: 94vh; border-radius: 18px 18px 0 0; }
}
</style>
