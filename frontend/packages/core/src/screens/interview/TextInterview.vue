<script setup lang="ts">
// Chat-style interview over SSE: the interviewer's reply streams in word-chunks.
import { computed, nextTick, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, streamSSE, type Interview, type Interviewer, type Question, type Turn } from '@iq/core/api/client'
import type { CodeSubmitOut } from '@iq/core/api/features'
import CodePanel from '@iq/core/components/CodePanel.vue'
import AvatarImg from '@iq/core/components/AvatarImg.vue'
import { useNav } from '@iq/core/nav'
import { platform } from '@iq/core/platform'
import InterviewHeader from '@iq/core/screens/interview/InterviewHeader.vue'

const props = defineProps<{ interview: Interview & { turns: Turn[] }; total: number; persona: Interviewer | null; experts: Interviewer[]; questions: Question[] }>()
const { t } = useI18n()
const nav = useNav()

interface Msg { role: 'interviewer' | 'candidate'; text: string; followUp?: boolean; streaming?: boolean; speaker?: string | null }
const msgs = ref<Msg[]>(props.interview.turns.map((tu) => ({ role: tu.role, text: tu.content, followUp: tu.is_follow_up, speaker: tu.speaker })))
// Panel: who is who. Solo interviews → no labels.
const isPanel = computed(() => (props.interview.panel?.length ?? 0) > 1)
const expert = (key?: string | null) => props.experts.find((p) => p.key === key) ?? null
// Live coding: the current question (last asked) decides whether the editor is offered.
const currentQid = ref<string | null>([...props.interview.turns].reverse().find((tu) => tu.role === 'interviewer' && tu.question_id)?.question_id ?? null)
const currentQ = computed(() => props.questions.find((q) => q.id === currentQid.value) ?? null)
const showCode = ref(false)
function onCodeSubmitted(out: CodeSubmitOut) {
  msgs.value.push({ role: 'candidate', text: `⌨ ${t('ai.code.title')} · ${t('ai.code.review')}: ${out.review.correctness}/5` })
  for (const u of out.utterances) {
    msgs.value.push({ role: 'interviewer', text: u.text, followUp: u.is_follow_up, speaker: u.speaker })
    if (u.question_id) { currentQid.value = u.question_id; if (!u.is_follow_up) asked.value.add(u.question_id) }
  }
  if (out.done) done.value = true
  showCode.value = false
  scroll()
}
const asked = ref(new Set(props.interview.turns.filter((tu) => tu.role === 'interviewer' && tu.question_id).map((tu) => tu.question_id!)))
const draft = ref('')
const busy = ref(false)
const done = ref(!['created', 'live'].includes(props.interview.status))
const error = ref('')
const startedAt = ref<number | null>(props.interview.started_at ? Date.parse(props.interview.started_at) : null)
const list = ref<HTMLElement | null>(null)

const scroll = () => nextTick(() => list.value?.scrollTo({ top: list.value.scrollHeight, behavior: 'smooth' }))

function onEvent(event: string, data: any) {
  if (event === 'delta') {
    let last = msgs.value.at(-1)
    if (!last?.streaming) { last = { role: 'interviewer', text: '', streaming: true }; msgs.value.push(last) }
    last.text += data.text
  } else if (event === 'turn') {
    const last = msgs.value.at(-1)!
    Object.assign(last, { text: data.text, followUp: data.is_follow_up, streaming: false, speaker: data.speaker })
    if (data.question_id) currentQid.value = data.question_id
    if (data.question_id && !data.is_follow_up) asked.value.add(data.question_id)
  } else if (event === 'done') {
    if (data.interview_done) { done.value = true; platform().haptic('success') }
  }
  scroll()
}

async function run(path: string, body: unknown) {
  busy.value = true
  error.value = ''
  try { await streamSSE(path, body, onEvent) }
  catch (e: any) { error.value = e?.message ?? t('common.error') }
  finally { busy.value = false; scroll() }
}

onMounted(async () => {
  scroll()
  if (props.interview.status === 'created') {
    startedAt.value = Date.now()
    await run(`/interviews/${props.interview.id}/start`, null)
  }
})

async function send() {
  const text = draft.value.trim()
  if (!text || busy.value || done.value) return
  msgs.value.push({ role: 'candidate', text })
  draft.value = ''
  platform().haptic('light')
  scroll()
  // No duration in text mode → speaking-pace metrics stay voice/video-only.
  await run(`/interviews/${props.interview.id}/messages`, { content: text })
}
function onKey(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); void send() }
}
async function end() {
  if (!confirm(t('interview.endConfirm'))) return
  await api.endInterview(props.interview.id)
  done.value = true
}
const look = computed(() => props.interview.interviewer_appearance)
</script>

<template>
  <div class="ti">
    <InterviewHeader :persona="persona" :look="look" :asked="asked.size" :total="total" :started-at="startedAt" :done="done" @end="end" />
    <div ref="list" class="ti-list">
      <div v-for="(m, i) in msgs" :key="i" class="msg" :class="m.role">
        <span v-if="isPanel && m.role === 'interviewer' && expert(m.speaker)" class="who" data-test="speaker">
          <AvatarImg :look="expert(m.speaker)!.appearance" :id="`sp-${i}`" round :size="22" /> {{ expert(m.speaker)!.name }} · {{ expert(m.speaker)!.title }}
        </span>
        <span v-if="m.followUp" class="iq-pill iq-pill--primary fu">{{ t('interview.followUp') }}</span>
        <p :class="{ streaming: m.streaming }">{{ m.text }}</p>
      </div>
      <div v-if="busy && msgs.at(-1)?.role === 'candidate'" class="msg interviewer"><p class="typing"><span /><span /><span /></p></div>
      <div v-if="done" class="iq-card finished">
        <h3>{{ t('interview.done') }}</h3>
        <button class="iq-btn iq-btn--primary" @click="nav.results(interview.id)">{{ t('interview.seeResults') }} →</button>
      </div>
      <p v-if="error" class="iq-error">{{ error }}</p>
    </div>
    <div v-if="!done && currentQ?.type === 'coding'" class="code-bar">
      <button class="iq-btn iq-btn--primary" data-test="open-code" @click="showCode = true">{{ t('ai.code.open') }}</button>
    </div>
    <div v-if="showCode && currentQ" class="drawer" @click.self="showCode = false">
      <CodePanel :interview-id="interview.id" :question="currentQ" class="drawer-body" @submitted="onCodeSubmitted" @close="showCode = false" />
    </div>
    <form v-if="!done" class="ti-input" @submit.prevent="send">
      <textarea v-model="draft" class="iq-textarea" rows="2" :placeholder="t('interview.placeholder')" :disabled="busy" @keydown="onKey" />
      <button class="iq-btn iq-btn--primary send" :disabled="busy || !draft.trim()">➤</button>
    </form>
  </div>
</template>

<style scoped>
.ti { display: flex; flex-direction: column; height: 100%; min-height: 0; }
.ti-list { flex: 1; overflow-y: auto; padding: 20px max(16px, calc((100% - 820px) / 2)); display: flex; flex-direction: column; gap: 12px; }
.msg { max-width: 78%; display: flex; flex-direction: column; gap: 4px; }
.msg p { padding: 12px 16px; border-radius: 16px; white-space: pre-wrap; line-height: 1.55; }
.msg.interviewer { align-self: flex-start; }
.msg.interviewer p { background: var(--iq-surface); border: 1px solid var(--iq-border); border-top-left-radius: 4px; }
.msg.candidate { align-self: flex-end; }
.msg.candidate p { background: var(--iq-primary); color: #fff; border-top-right-radius: 4px; }
.fu { align-self: flex-start; }
.who { display: inline-flex; gap: 6px; align-items: center; font-size: 12px; font-weight: 600; color: var(--iq-muted); }
.code-bar { display: flex; justify-content: center; padding: 8px; background: var(--iq-primary-50); }
.drawer { position: fixed; inset: 0; z-index: 50; background: rgb(15 20 30 / .35); display: flex; justify-content: flex-end; }
.drawer-body { width: min(760px, 100%); box-shadow: var(--iq-shadow-lg); }
.streaming::after { content: '▍'; animation: blink 1s steps(2) infinite; color: var(--iq-primary); }
@keyframes blink { 50% { opacity: 0; } }
.typing { display: flex; gap: 4px; }
.typing span { width: 7px; height: 7px; border-radius: 50%; background: var(--iq-faint); animation: bounce 1.2s infinite; }
.typing span:nth-child(2) { animation-delay: .15s; } .typing span:nth-child(3) { animation-delay: .3s; }
@keyframes bounce { 0%, 60%, 100% { transform: none; } 30% { transform: translateY(-5px); } }
.finished { align-self: center; display: flex; flex-direction: column; gap: 12px; align-items: center; text-align: center; margin-top: 12px; }
.ti-input { display: flex; gap: 10px; align-items: flex-end; padding: 12px max(16px, calc((100% - 820px) / 2)) calc(12px + var(--iq-safe-bottom)); background: var(--iq-surface); border-top: 1px solid var(--iq-border); }
.ti-input textarea { resize: none; max-height: 160px; }
.send { min-width: 48px; min-height: 48px; border-radius: 14px; font-size: 18px; }
@media (max-width: 560px) { .msg { max-width: 90%; } }
</style>
