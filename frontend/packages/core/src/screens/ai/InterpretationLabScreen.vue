<script setup lang="ts">
// Comtor lab: consecutive interpreting drills (listen → interpret → scored on meaning,
// key terms, register and latency), JD glossary flashcards, and progress stats.
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, type Lang } from '@iq/core/api/client'
import { ai, type Glossary, type InterpAttempt, type InterpSession, type InterpStats } from '@iq/core/api/features'
import { speak } from '@iq/core/platform'
import { bcp47 } from '@iq/core/composables/useSpeech'
import MicButton from '@iq/core/components/MicButton.vue'
import DocPicker from '@iq/core/components/DocPicker.vue'
import Sparkline from '@iq/core/components/Sparkline.vue'

const { t, locale } = useI18n()
type Tab = 'practice' | 'glossary' | 'stats'
const tab = ref<Tab>('practice')
const error = ref('')
const busy = ref(false)
const languages = ref<{ code: Lang; native_name: string }[]>([])
const glossaries = ref<Glossary[]>([])
const sessions = ref<InterpSession[]>([])
const stats = ref<InterpStats | null>(null)
const sess = ref<InterpSession | null>(null)
const form = ref({ source_language: 'ja' as Lang, target_language: 'vi' as Lang, level: 'business', topic: '', count: 3, glossary_id: '' })
const gForm = ref({ jd_id: null as string | null, topic: '' })

onMounted(async () => {
  try {
    ;[languages.value, glossaries.value, sessions.value] = await Promise.all([api.meta.languages(), ai.glossaries(), ai.interpSessions()])
    sess.value = sessions.value[0] ?? null
    form.value.topic = locale.value === 'vi' ? 'thay đổi đặc tả và lịch release' : 'spec changes and the release schedule'
  } catch (e: any) { error.value = e?.message ?? t('common.error') }
})
async function wrap<T>(fn: () => Promise<T>) {
  busy.value = true; error.value = ''
  try { return await fn() } catch (e: any) { error.value = e?.message ?? t('common.error') } finally { busy.value = false }
}

// ---------------------------------------------------------------- practice
const idx = ref(0)
const showText = ref(false)
const draft = ref('')
const timing = ref<{ latencyMs: number | null; durationMs: number | null }>({ latencyMs: null, durationMs: null })
const last = ref<InterpAttempt | null>(null)
const mic = ref<InstanceType<typeof MicButton> | null>(null)
const item = computed(() => sess.value?.items[idx.value])

async function createSession() {
  const s = await wrap(() => ai.createInterpSession({ ...form.value, glossary_id: form.value.glossary_id || undefined }))
  if (s) { sessions.value = [s, ...sessions.value]; pick(s) }
}
function pick(s: InterpSession) { sess.value = s; idx.value = 0; reset() }
function reset() { draft.value = ''; last.value = null; showText.value = false; timing.value = { latencyMs: null, durationMs: null } }
async function listen() {
  if (!item.value || !sess.value) return
  await speak(item.value.source_text, bcp47(sess.value.source_language), 0.95)
  mic.value?.cue() // latency = end of source audio → first sound of the interpretation
}
async function score() {
  if (!sess.value || !draft.value.trim()) return
  const a = await wrap(() => ai.interpAttempt(sess.value!.id, idx.value, { text: draft.value.trim(), latency_ms: timing.value.latencyMs ?? undefined, duration_ms: timing.value.durationMs ?? undefined }))
  if (a) { last.value = a; sess.value.items[idx.value].attempts.push(a) }
}
const go = (d: number) => { idx.value = Math.max(0, Math.min((sess.value?.items.length ?? 1) - 1, idx.value + d)); reset() }

// ---------------------------------------------------------------- glossary flashcards
const gloss = ref<Glossary | null>(null)
const deck = ref<number[]>([])
const flipped = ref(false)
function openGlossary(g: Glossary) { gloss.value = g; deck.value = g.terms.map((_, i) => i); flipped.value = false }
async function createGlossary() {
  const g = await wrap(() => ai.createGlossary({ source_language: form.value.source_language, target_language: form.value.target_language, jd_id: gForm.value.jd_id ?? undefined, topic: gForm.value.topic, count: 20 }))
  if (g) { glossaries.value = [g, ...glossaries.value]; openGlossary(g) }
}
const card = computed(() => (gloss.value && deck.value.length ? gloss.value.terms[deck.value[0]] : null))
function answerCard(known: boolean) {
  const [head, ...rest] = deck.value
  deck.value = known ? rest : [...rest, head]
  flipped.value = false
}

async function openStats() { tab.value = 'stats'; stats.value = await wrap(() => ai.interpStats()) ?? null }
const pct = (x: number | null | undefined) => (x == null ? '–' : `${Math.round(x * 100)}%`)
</script>

<template>
  <div class="iq iq-screen">
    <header class="iq-app-hide"><h1>{{ t('ai.interp.title') }}</h1><p class="iq-muted">{{ t('ai.interp.subtitle') }}</p></header>
    <div class="tabs">
      <button v-for="x in (['practice', 'glossary', 'stats'] as Tab[])" :key="x" :aria-pressed="tab === x" :data-test="`interp-tab-${x}`" @click="x === 'stats' ? openStats() : (tab = x)">{{ t(`ai.interp.tabs.${x}`) }}</button>
    </div>
    <p v-if="error" class="iq-error">{{ error }}</p>

    <template v-if="tab === 'practice'">
      <section class="iq-card form">
        <div class="grid">
          <label class="iq-label">{{ t('ai.interp.from') }}<select v-model="form.source_language" class="iq-select"><option v-for="l in languages" :key="l.code" :value="l.code">{{ l.native_name }}</option></select></label>
          <label class="iq-label">{{ t('ai.interp.to') }}<select v-model="form.target_language" class="iq-select"><option v-for="l in languages" :key="l.code" :value="l.code">{{ l.native_name }}</option></select></label>
          <label class="iq-label">{{ t('ai.interp.level') }}<select v-model="form.level" class="iq-select"><option v-for="l in ['basic', 'intermediate', 'business', 'advanced']" :key="l" :value="l">{{ t(`ai.interp.levels.${l}`) }}</option></select></label>
          <label class="iq-label">{{ t('ai.interp.count') }}<input v-model.number="form.count" class="iq-input" type="number" min="1" max="10" /></label>
          <label class="iq-label wide">{{ t('ai.interp.topic') }}<input v-model="form.topic" class="iq-input" /></label>
          <label class="iq-label">{{ t('ai.interp.glossary') }}<select v-model="form.glossary_id" class="iq-select"><option value="">{{ t('ai.interp.none') }}</option><option v-for="g in glossaries" :key="g.id" :value="g.id">{{ g.title }}</option></select></label>
        </div>
        <div class="iq-row">
          <button class="iq-btn iq-btn--primary" :disabled="busy || form.source_language === form.target_language" data-test="interp-create" @click="createSession"><span v-if="busy" class="iq-spinner" />{{ busy ? t('ai.interp.generating') : t('ai.interp.newSession') }}</button>
          <select v-if="sessions.length > 1" class="iq-select auto" :value="sess?.id" @change="pick(sessions.find((s) => s.id === ($event.target as HTMLSelectElement).value)!)">
            <option v-for="s in sessions" :key="s.id" :value="s.id">{{ s.source_language }}→{{ s.target_language }} · {{ s.topic }}</option>
          </select>
        </div>
      </section>

      <section v-if="sess && item" class="iq-card passage" data-test="interp-item">
        <div class="iq-row between">
          <span class="iq-pill iq-pill--primary">{{ idx + 1 }}/{{ sess.items.length }} · {{ sess.source_language.toUpperCase() }} → {{ sess.target_language.toUpperCase() }}</span>
          <div class="iq-row"><button class="iq-btn iq-btn--ghost" :disabled="idx === 0" @click="go(-1)">←</button><button class="iq-btn iq-btn--ghost" :disabled="idx === sess.items.length - 1" @click="go(1)">→</button></div>
        </div>
        <p v-if="item.context" class="iq-faint">{{ item.context }}</p>
        <div class="iq-row">
          <button class="iq-btn iq-btn--primary" @click="listen">{{ t('ai.interp.listen') }}</button>
          <button class="iq-btn" @click="showText = !showText">{{ showText ? t('ai.interp.hideText') : t('ai.interp.showText') }}</button>
        </div>
        <blockquote v-if="showText" class="src" :lang="sess.source_language">{{ item.source_text }}</blockquote>
        <div v-if="item.key_terms.length" class="iq-row terms"><span v-for="k in item.key_terms" :key="k.term" class="iq-pill">{{ k.term }}</span></div>
        <h3>{{ t('ai.interp.yourTurn') }}</h3>
        <MicButton ref="mic" v-model="draft" :lang="sess.target_language" :start-label="t('ai.interp.record')" :stop-label="t('ai.interp.stopRecord')" @stopped="timing = $event" />
        <textarea v-model="draft" class="iq-textarea" rows="3" :placeholder="t('ai.interp.type')" :lang="sess.target_language" data-test="interp-draft" />
        <button class="iq-btn iq-btn--primary score-btn" :disabled="busy || !draft.trim()" data-test="interp-score" @click="score"><span v-if="busy" class="iq-spinner" />{{ t('ai.interp.score') }}</button>

        <div v-if="last" class="result" data-test="interp-result">
          <div class="metrics">
            <div><span class="iq-faint">{{ t('ai.interp.accuracy') }}</span><strong>{{ last.accuracy }}/5</strong></div>
            <div><span class="iq-faint">{{ t('ai.interp.fluency') }}</span><strong>{{ last.fluency }}/5</strong></div>
            <div><span class="iq-faint">{{ t('ai.interp.formality') }}</span><strong>{{ last.formality }}/5</strong></div>
            <div><span class="iq-faint">{{ t('ai.interp.terms') }}</span><strong>{{ pct(last.term_rate) }}</strong></div>
            <div v-if="last.latency"><span class="iq-faint">{{ t('ai.interp.latency') }}</span><strong>{{ (last.latency_ms! / 1000).toFixed(1) }}s · {{ t(`ai.interp.latencyLabel.${last.latency}`) }}</strong></div>
          </div>
          <p v-if="last.terms_missed.length" class="iq-faint">✗ {{ last.terms_missed.join(', ') }}</p>
          <div v-if="last.omissions.length"><h4>{{ t('ai.interp.omissions') }}</h4><ul><li v-for="x in last.omissions" :key="x">{{ x }}</li></ul></div>
          <div v-if="last.additions.length"><h4>{{ t('ai.interp.additions') }}</h4><ul><li v-for="x in last.additions" :key="x">{{ x }}</li></ul></div>
          <div v-if="last.mistranslations.length"><h4>{{ t('ai.interp.mistranslations') }}</h4>
            <ul><li v-for="m in last.mistranslations" :key="m.source"><b>{{ m.source }}</b>: <s>{{ m.wrong }}</s> → {{ m.better }}</li></ul></div>
          <ul v-if="last.register_notes.length"><li v-for="x in last.register_notes" :key="x">{{ x }}</li></ul>
          <p v-if="last.back_translation"><b>{{ t('ai.interp.backTranslation') }}:</b> {{ last.back_translation }}</p>
          <p v-if="last.better_version"><b>{{ t('ai.interp.better') }}:</b> {{ last.better_version }}</p>
          <details><summary>{{ t('ai.interp.reference') }}</summary><p>{{ item.reference }}</p></details>
        </div>
      </section>
    </template>

    <template v-else-if="tab === 'glossary'">
      <section class="iq-card form">
        <div class="grid">
          <DocPicker v-model="gForm.jd_id" kind="jd" :label="t('ai.interp.fromJd')" optional preselect />
          <label class="iq-label">{{ t('ai.interp.topic') }}<input v-model="gForm.topic" class="iq-input" /></label>
        </div>
        <button class="iq-btn iq-btn--primary" :disabled="busy" @click="createGlossary"><span v-if="busy" class="iq-spinner" />{{ t('ai.interp.newGlossary') }} ({{ form.source_language }}→{{ form.target_language }})</button>
      </section>
      <div class="iq-row"><button v-for="g in glossaries" :key="g.id" class="iq-choice sm" :aria-pressed="gloss?.id === g.id" @click="openGlossary(g)">{{ g.title }} · {{ g.terms.length }}</button></div>
      <section v-if="gloss" class="iq-card cards">
        <template v-if="card">
          <span class="iq-faint">{{ t('ai.interp.cardsLeft', { n: deck.length }) }}</span>
          <button class="flash" :class="{ flipped }" data-test="flashcard" @click="flipped = !flipped">
            <template v-if="!flipped"><span class="big" :lang="gloss.source_language">{{ card.term }}</span><span v-if="card.reading" class="iq-muted">{{ card.reading }}</span></template>
            <template v-else><span class="big">{{ card.translation }}</span><span class="iq-faint">{{ card.category }}{{ card.note ? ' · ' + card.note : '' }}</span></template>
          </button>
          <div class="iq-row center">
            <button class="iq-btn" @click="answerCard(false)">↻ {{ t('ai.interp.again') }}</button>
            <button class="iq-btn" @click="speak(card.term, bcp47(gloss.source_language))">🔊</button>
            <button class="iq-btn iq-btn--primary" @click="answerCard(true)">✓ {{ t('ai.interp.known') }}</button>
          </div>
        </template>
        <p v-else>{{ t('ai.interp.allKnown') }} <button class="iq-btn" @click="openGlossary(gloss)">↻</button></p>
        <details><summary>{{ gloss.terms.length }} terms</summary>
          <table class="tbl"><tbody><tr v-for="x in gloss.terms" :key="x.term"><td :lang="gloss.source_language">{{ x.term }}</td><td class="iq-faint">{{ x.reading }}</td><td>{{ x.translation }}</td></tr></tbody></table>
        </details>
      </section>
    </template>

    <template v-else>
      <div v-if="!stats" class="iq-card"><span class="iq-spinner" /></div>
      <p v-else-if="!stats.attempts" class="iq-card iq-muted">{{ t('ai.interp.emptyStats') }}</p>
      <section v-else class="iq-card">
        <div class="metrics">
          <div><span class="iq-faint">{{ t('ai.interp.attempts') }}</span><strong>{{ stats.attempts }}</strong></div>
          <div><span class="iq-faint">{{ t('ai.interp.avg') }}</span><strong>{{ stats.overall?.toFixed(1) }}/5</strong></div>
          <div><span class="iq-faint">{{ t('ai.interp.accuracy') }}</span><strong>{{ stats.accuracy?.toFixed(1) }}/5</strong></div>
          <div><span class="iq-faint">{{ t('ai.interp.termRate') }}</span><strong>{{ pct(stats.term_rate) }}</strong></div>
          <div><span class="iq-faint">{{ t('ai.interp.avgLatency') }}</span><strong>{{ stats.latency_ms != null ? (stats.latency_ms / 1000).toFixed(1) + 's' : '–' }}</strong></div>
        </div>
        <Sparkline v-if="stats.recent.length > 1" :values="stats.recent" />
      </section>
    </template>
  </div>
</template>

<style scoped>
.between { justify-content: space-between; }
.center { justify-content: center; }
.tabs { display: inline-flex; border: 1px solid var(--iq-border); border-radius: 12px; overflow: hidden; align-self: flex-start; background: var(--iq-surface); }
.tabs button { border: 0; background: transparent; padding: 10px 18px; font: 600 14px var(--iq-font); color: var(--iq-muted); cursor: pointer; }
.tabs button[aria-pressed="true"] { background: var(--iq-primary); color: #fff; }
.form { display: flex; flex-direction: column; gap: 14px; }
.form > .iq-btn { align-self: flex-start; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap: 12px; }
.wide { grid-column: span 2; }
.auto { width: auto; }
.passage { display: flex; flex-direction: column; gap: 12px; }
.src { margin: 0; padding: 14px; font-size: 18px; line-height: 1.7; background: var(--iq-surface-2); border-radius: 10px; }
.terms { gap: 6px; }
.score-btn { align-self: flex-start; }
.result { display: flex; flex-direction: column; gap: 10px; border-top: 1px solid var(--iq-border); padding-top: 14px; }
.result ul { margin: 4px 0 0; padding-left: 20px; }
.result h4 { margin: 0; font-size: 14px; }
.metrics { display: grid; grid-template-columns: repeat(auto-fill, minmax(120px, 1fr)); gap: 12px; }
.metrics > div { display: flex; flex-direction: column; gap: 2px; padding: 10px 12px; border-radius: 10px; background: var(--iq-surface-2); }
.metrics strong { font-size: 18px; }
.sm { padding: 8px 12px; }
.cards { display: flex; flex-direction: column; gap: 14px; align-items: center; }
.flash { width: min(420px, 100%); min-height: 200px; border-radius: 18px; border: 1.5px solid var(--iq-border); background: var(--iq-surface); display: flex; flex-direction: column; gap: 8px; align-items: center; justify-content: center; cursor: pointer; font: inherit; color: inherit; box-shadow: var(--iq-shadow); }
.flash.flipped { background: var(--iq-primary-50); border-color: var(--iq-primary); }
.big { font-size: 30px; font-weight: 700; }
.tbl { width: 100%; border-collapse: collapse; margin-top: 8px; }
.tbl td { padding: 6px 8px; border-bottom: 1px solid var(--iq-border); }
@media (max-width: 640px) { .wide { grid-column: auto; } }
</style>
