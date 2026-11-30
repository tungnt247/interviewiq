<script setup lang="ts">
// FEAT-001 — SDLC simulation: list/create sessions, or play one session stage by stage.
// Hidden scenario data never reaches this screen before the server reveals it (AC-2).
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, type Lang } from '@iq/core/api/client'
import { ai, type RunResult, type SdlcSession, type SdlcStageKey } from '@iq/core/api/features'
import { runTests } from '@iq/core/coding/runner'
import { useNav } from '@iq/core/nav'
import { platform } from '@iq/core/platform'
import { fmtDate } from '@iq/core/ui/format'
import DocPicker from '@iq/core/components/DocPicker.vue'
import MicButton from '@iq/core/components/MicButton.vue'
import ScoreRing from '@iq/core/components/ScoreRing.vue'

const props = defineProps<{ id?: string }>()
const { t, locale } = useI18n()
const nav = useNav()
const error = ref('')
const busy = ref(false)

// ---------------------------------------------------------------- list + create
const sessions = ref<SdlcSession[]>([])
const languages = ref<{ code: Lang; native_name: string }[]>([])
const form = ref({ role: 'backend' as SdlcSession['role'], level: 'mid' as SdlcSession['level'], language: (locale.value === 'vi' ? 'vi' : 'en') as Lang, jd_id: null as string | null })
const ROLES = ['backend', 'frontend', 'fullstack', 'qa', 'ba'] as const

// ---------------------------------------------------------------- one session
const s = ref<SdlcSession | null>(null)
const viewKey = ref<SdlcStageKey | null>(null)
const question = ref('')
const draft = ref<Record<string, string>>({})
const code = ref('')
const run = ref<RunResult | null>(null)
const chatEl = ref<HTMLElement | null>(null)

async function load() {
  error.value = ''
  try {
    if (props.id) {
      s.value = await ai.sdlcGet(props.id)
      code.value = s.value.scenario.coding.starter_code
      viewKey.value = active.value?.key ?? s.value.stages.at(-1)!.key
    } else {
      ;[sessions.value, languages.value] = await Promise.all([ai.sdlcList(), api.meta.languages()])
    }
  } catch (e: any) { error.value = e?.message ?? t('common.error') }
}
onMounted(load)
watch(() => props.id, () => { s.value = null; void load() })

const active = computed(() => s.value?.stages.find((x) => x.status === 'active') ?? null)
const viewed = computed(() => s.value?.stages.find((x) => x.key === viewKey.value) ?? null)
const canSubmit = computed(() => {
  const v = viewed.value
  if (!v || v.status !== 'active' || busy.value) return false
  return (draft.value[v.key] ?? '').trim().length >= 20
})

async function create() {
  busy.value = true; error.value = ''
  try {
    const x = await ai.sdlcCreate({ ...form.value, jd_id: form.value.jd_id ?? undefined })
    nav.tool('sdlc', x.id)
  } catch (e: any) { error.value = e?.message ?? t('common.error') } finally { busy.value = false }
}

async function ask() {
  const msg = question.value.trim()
  if (!msg || !s.value) return
  busy.value = true; error.value = ''
  s.value.chat.push({ role: 'user', text: msg })
  question.value = ''
  try {
    const r = await ai.sdlcAsk(s.value.id, msg)
    s.value.chat.push({ role: 'stakeholder', text: r.reply })
    s.value.questions_left = r.questions_left
  } catch (e: any) { s.value.chat.pop(); question.value = msg; error.value = e?.message ?? t('common.error') }
  finally { busy.value = false; await nextTick(); chatEl.value?.scrollTo({ top: chatEl.value.scrollHeight }) }
}

async function runIt() {
  const c = s.value!.scenario.coding
  run.value = await runTests(code.value, c.function_name, c.tests)
}

async function submitStage() {
  const v = viewed.value!
  busy.value = true; error.value = ''
  try {
    if (v.key === 'implement' && !run.value) await runIt()
    const body = v.key === 'implement'
      ? { text: draft.value[v.key], code: code.value, run_result: run.value ? { passed: run.value.passed, total: run.value.total } : undefined }
      : { text: draft.value[v.key] }
    s.value = await ai.sdlcSubmit(s.value!.id, v.key, body)
    platform().haptic('success')
    viewKey.value = v.key // stay to read the result; the next stage tab is now unlocked
  } catch (e: any) { error.value = e?.message ?? t('common.error') } finally { busy.value = false }
}

const pct = (x: number) => `${Math.round(x * 100)}%`
const tone = (n: number) => (n >= 4 ? 'good' : n >= 3 ? 'mid' : 'low')
</script>

<template>
  <div class="iq iq-screen">
    <header class="iq-app-hide"><h1>{{ s ? s.scenario.title : t('ai.sdlc.title') }}</h1><p class="iq-muted">{{ s ? s.scenario.context : t('ai.sdlc.subtitle') }}</p></header>
    <p v-if="error" class="iq-error" data-test="sdlc-error">{{ error }}</p>

    <!-- list + create -->
    <template v-if="!id">
      <section class="iq-card form">
        <div class="grid">
          <label class="iq-label">{{ t('ai.sdlc.role') }}
            <select v-model="form.role" class="iq-select" data-test="sdlc-role"><option v-for="r in ROLES" :key="r" :value="r">{{ t(`ai.sdlc.roles.${r}`) }}</option></select></label>
          <label class="iq-label">{{ t('ai.sdlc.level') }}
            <select v-model="form.level" class="iq-select"><option v-for="l in ['junior', 'mid', 'senior']" :key="l" :value="l">{{ t(`ai.sdlc.levels.${l}`) }}</option></select></label>
          <label class="iq-label">{{ t('ai.sdlc.language') }}
            <select v-model="form.language" class="iq-select"><option v-for="l in languages" :key="l.code" :value="l.code">{{ l.native_name }}</option></select></label>
          <DocPicker v-model="form.jd_id" kind="jd" :label="t('ai.sdlc.jd')" optional />
        </div>
        <button class="iq-btn iq-btn--primary" :disabled="busy" data-test="sdlc-create" @click="create"><span v-if="busy" class="iq-spinner" />{{ busy ? t('ai.sdlc.creating') : t('ai.sdlc.start') }}</button>
      </section>
      <p v-if="!sessions.length" class="iq-muted">{{ t('ai.sdlc.empty') }}</p>
      <div class="list">
        <button v-for="x in sessions" :key="x.id" class="iq-card item" @click="nav.tool('sdlc', x.id)">
          <div class="iq-row between"><strong>{{ x.scenario.title }}</strong><span v-if="x.report" class="iq-pill iq-pill--primary">{{ x.report.overall }}/5</span></div>
          <span class="iq-faint">{{ t(`ai.sdlc.roles.${x.role}`) }} · {{ t(`ai.sdlc.levels.${x.level}`) }} · {{ x.language.toUpperCase() }} · {{ fmtDate(x.created_at, locale) }}</span>
          <div class="mini"><span v-for="st in x.stages" :key="st.key" :class="st.status" /></div>
        </button>
      </div>
    </template>

    <!-- one session -->
    <template v-else-if="s">
      <section class="iq-card brief">
        <div class="iq-row between"><span class="iq-pill">{{ t(`ai.sdlc.roles.${s.role}`) }} · {{ t(`ai.sdlc.levels.${s.level}`) }}</span><span class="iq-faint">{{ s.scenario.stakeholder }}</span></div>
        <p class="lead">“{{ s.scenario.brief }}”</p>
      </section>

      <!-- stage stepper -->
      <nav class="steps" data-test="sdlc-steps">
        <button v-for="(st, i) in s.stages" :key="st.key" class="step" :class="[st.status, { on: st.key === viewKey }]" :disabled="st.status === 'locked'" :data-test="`step-${st.key}`" @click="viewKey = st.key">
          <span class="n">{{ st.status === 'done' ? '✓' : i + 1 }}</span>
          <span class="lbl">{{ t(`ai.sdlc.stages.${st.key}`) }}</span>
          <span v-if="st.result" class="sc" :class="tone(st.result.score)">{{ st.result.score }}</span>
        </button>
      </nav>

      <div v-if="viewed" class="stage" :class="{ split: viewed.key === 'requirements' && viewed.status === 'active' }">
        <!-- stakeholder chat (requirements, while active) -->
        <section v-if="viewed.key === 'requirements' && viewed.status === 'active'" class="iq-card chat" data-test="sdlc-chat">
          <div class="iq-row between"><h3>💬 {{ t('ai.sdlc.stakeholder') }}</h3><span class="iq-pill" :class="s.questions_left ? 'iq-pill--primary' : 'iq-pill--warn'" data-test="sdlc-left">{{ t('ai.sdlc.left', { n: s.questions_left }) }}</span></div>
          <div ref="chatEl" class="msgs">
            <p v-for="(m, i) in s.chat" :key="i" :class="m.role">{{ m.text }}</p>
            <p v-if="busy && !canSubmit" class="stakeholder"><span class="iq-spinner" /></p>
          </div>
          <form class="iq-row" @submit.prevent="ask">
            <input v-model="question" class="iq-input grow" :placeholder="t('ai.sdlc.askPh')" :disabled="!s.questions_left" maxlength="1000" data-test="sdlc-question" />
            <button class="iq-btn iq-btn--primary" :disabled="busy || !question.trim() || !s.questions_left">{{ t('ai.sdlc.ask') }}</button>
          </form>
        </section>

        <section class="iq-card work" :data-test="`stage-${viewed.key}`">
          <h3>{{ t(`ai.sdlc.stages.${viewed.key}`) }}</h3>
          <p class="iq-faint">{{ t(`ai.sdlc.hints.${viewed.key}`) }}</p>

          <template v-if="viewed.key === 'implement'">
            <div class="coding"><strong>{{ t('ai.sdlc.coding') }}:</strong> {{ s.scenario.coding.prompt }}</div>
            <textarea v-model="code" class="editor" spellcheck="false" :readonly="viewed.status !== 'active'" data-test="sdlc-code" />
            <div class="iq-row">
              <button v-if="viewed.status === 'active'" class="iq-btn" data-test="sdlc-run" @click="runIt">{{ t('ai.sdlc.run') }}</button>
              <span v-if="run" class="iq-pill" :class="run.passed === run.total ? 'iq-pill--success' : 'iq-pill--danger'" data-test="sdlc-run-result">{{ run.error === 'timeout' ? t('ai.code.timeout') : t('ai.sdlc.passed', { p: run.passed, t: run.total }) }}</span>
            </div>
          </template>

          <template v-if="viewed.status === 'active'">
            <textarea v-model="draft[viewed.key]" class="iq-textarea" :rows="viewed.key === 'implement' ? 4 : 10" maxlength="8000"
                      :placeholder="viewed.key === 'implement' ? t('ai.sdlc.explain') : t('ai.sdlc.yourAnswer')" :lang="s.language" data-test="sdlc-draft" />
            <div class="iq-row between">
              <MicButton v-model="draft[viewed.key]" :lang="s.language" />
              <span class="iq-faint">{{ (draft[viewed.key] ?? '').length }}/8000</span>
              <button class="iq-btn iq-btn--primary" :disabled="!canSubmit" data-test="sdlc-submit" @click="submitStage">
                <span v-if="busy" class="iq-spinner" />{{ busy ? t('ai.sdlc.submitting') : t('ai.sdlc.submit') }}</button>
            </div>
          </template>

          <!-- stage result -->
          <div v-if="viewed.result" class="result" data-test="sdlc-result">
            <div class="iq-row">
              <strong class="big" :class="tone(viewed.result.score)">{{ t('ai.sdlc.score', { n: viewed.result.score }) }}</strong>
              <span v-if="viewed.result.metric" class="iq-pill">{{ t(`ai.sdlc.metric.${viewed.result.metric.name}`) }}: {{ pct(viewed.result.metric.value) }}</span>
            </div>
            <p>{{ viewed.result.feedback }}</p>
            <div class="cols">
              <ul v-if="viewed.result.strengths.length" class="good"><li v-for="x in viewed.result.strengths" :key="x">✓ {{ x }}</li></ul>
              <ul v-if="viewed.result.gaps.length" class="gap"><li v-for="x in viewed.result.gaps" :key="x">△ {{ x }}</li></ul>
            </div>
            <div v-if="viewed.result.revealed.length" class="revealed" data-test="sdlc-revealed">
              <strong>🔓 {{ t(`ai.sdlc.revealed.${viewed.key === 'test_cases' ? 'test_cases' : 'requirements'}`) }}</strong>
              <ul><li v-for="x in viewed.result.revealed" :key="x">{{ x }}</li></ul>
            </div>
            <button v-if="active && active.key !== viewed.key" class="iq-btn iq-btn--primary" data-test="sdlc-next" @click="viewKey = active.key">{{ t(`ai.sdlc.stages.${active.key}`) }} →</button>
          </div>
          <p v-if="viewed.status === 'done' && !viewed.result" class="iq-faint">{{ t('ai.sdlc.locked') }}</p>
        </section>
      </div>

      <!-- report -->
      <section v-if="s.report" class="iq-card report" data-test="sdlc-report">
        <div class="iq-row">
          <ScoreRing :score="s.report.overall" />
          <div><h2>{{ t('ai.sdlc.report') }}</h2>
            <span class="iq-pill" :class="{ 'iq-pill--success': s.report.readiness === 'meets', 'iq-pill--warn': s.report.readiness === 'close', 'iq-pill--danger': s.report.readiness === 'below' }">
              {{ t(`ai.sdlc.readiness.${s.report.readiness}`, { level: t(`ai.sdlc.levels.${s.level}`) }) }}</span></div>
        </div>
        <p>{{ s.report.summary }}</p>
        <h3>{{ t('ai.sdlc.nextSteps') }}</h3>
        <ol><li v-for="x in s.report.next_steps" :key="x">{{ x }}</li></ol>
        <details v-if="s.hidden" data-test="sdlc-hidden"><summary>{{ t('ai.sdlc.review') }}</summary>
          <h4>{{ t('ai.sdlc.facts') }}</h4><ul><li v-for="f in s.hidden.facts" :key="f.id">{{ f.text }} <span class="iq-faint">({{ f.category }})</span></li></ul>
          <h4>{{ t('ai.sdlc.checklist') }}</h4><ul><li v-for="c in s.hidden.test_checklist" :key="c.id">{{ c.text }} <span class="iq-faint">({{ c.kind }})</span></li></ul>
          <h4>{{ t('ai.sdlc.rubric') }}</h4><ul><li v-for="r in [...s.hidden.design_rubric, ...s.hidden.deploy_rubric]" :key="r">{{ r }}</li></ul>
        </details>
      </section>
    </template>
    <div v-else-if="!error" class="iq-card"><span class="iq-spinner" /></div>
  </div>
</template>

<style scoped>
.between { justify-content: space-between; }
.grow { flex: 1; min-width: 0; }
.form { display: flex; flex-direction: column; gap: 14px; }
.form > .iq-btn { align-self: flex-start; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 12px; }
.list { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 14px; }
.item { text-align: left; font: inherit; color: inherit; cursor: pointer; display: flex; flex-direction: column; gap: 8px; }
.mini { display: flex; gap: 4px; } .mini span { flex: 1; height: 5px; border-radius: 99px; background: var(--iq-border); }
.mini .done { background: var(--iq-success); } .mini .active { background: var(--iq-primary); }
.brief .lead { font-size: 17px; font-style: italic; margin-top: 8px; }
.steps { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 2px; }
.step { flex: 1; min-width: 120px; display: flex; gap: 8px; align-items: center; padding: 10px 12px; border-radius: 12px; border: 1.5px solid var(--iq-border); background: var(--iq-surface); font: 600 14px var(--iq-font); color: var(--iq-text); cursor: pointer; }
.step:disabled { opacity: .5; cursor: not-allowed; }
.step.on { border-color: var(--iq-primary); box-shadow: 0 0 0 3px var(--iq-primary-50); }
.step .n { width: 24px; height: 24px; flex: none; border-radius: 50%; display: grid; place-items: center; background: var(--iq-surface-2); font-size: 12px; }
.step.done .n { background: var(--iq-success); color: #fff; } .step.active .n { background: var(--iq-primary); color: #fff; }
.step .lbl { flex: 1; text-align: left; white-space: nowrap; }
.sc { font-weight: 800; } .good, .sc.good, .big.good { color: var(--iq-success); } .sc.mid, .big.mid { color: var(--iq-warn); } .sc.low, .big.low { color: var(--iq-danger); }
.stage { display: grid; gap: 16px; }
.stage.split { grid-template-columns: minmax(280px, 2fr) 3fr; align-items: start; }
.chat { display: flex; flex-direction: column; gap: 10px; }
.msgs { display: flex; flex-direction: column; gap: 8px; max-height: 420px; overflow: auto; }
.msgs p { padding: 8px 12px; border-radius: 12px; max-width: 90%; white-space: pre-wrap; }
.msgs .user { align-self: flex-end; background: var(--iq-primary); color: #fff; }
.msgs .stakeholder { align-self: flex-start; background: var(--iq-surface-2); }
.work { display: flex; flex-direction: column; gap: 10px; }
.coding { padding: 10px 12px; border-radius: 10px; background: var(--iq-primary-50); font-size: 14px; }
.editor { min-height: 200px; resize: vertical; font: 13.5px/1.55 ui-monospace, Menlo, Consolas, monospace; padding: 12px; border-radius: 10px; border: 1px solid #262B36; background: #0F1320; color: #E6EAF2; }
.result { display: flex; flex-direction: column; gap: 10px; border-top: 1px solid var(--iq-border); padding-top: 12px; }
.result > .iq-btn { align-self: flex-start; }
.big { font-size: 22px; }
.cols { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.cols ul, .revealed ul, .report ul, .report ol { margin: 4px 0 0; padding-left: 20px; }
.good { list-style: none; padding-left: 0 !important; } .gap { list-style: none; padding-left: 0 !important; color: var(--iq-warn); }
.revealed { padding: 12px; border-radius: 10px; background: var(--iq-warn-50); }
.report { display: flex; flex-direction: column; gap: 10px; }
.report h4 { margin: 10px 0 0; }
@media (max-width: 760px) { .stage.split, .cols { grid-template-columns: 1fr; } .step { min-width: 110px; } }
</style>
