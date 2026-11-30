<script setup lang="ts">
// Mock onsite loop: list/create, or the detail of one loop (rounds → interviews → report).
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, type InterviewStyle, type Lang } from '@iq/core/api/client'
import { ai, type Onsite } from '@iq/core/api/features'
import { useNav } from '@iq/core/nav'
import { fmtDate, scoreTone } from '@iq/core/ui/format'
import DocPicker from '@iq/core/components/DocPicker.vue'
import ScoreRing from '@iq/core/components/ScoreRing.vue'

const props = defineProps<{ id?: string }>()
const { t, locale } = useI18n()
const nav = useNav()
const loops = ref<Onsite[]>([])
const loop = ref<Onsite | null>(null)
const error = ref('')
const busy = ref(false)
const form = ref({ cv_id: null as string | null, jd_id: null as string | null, domain: 'it', language: 'vi' as Lang, secondary_language: 'vi' as Lang, max_rounds: 3, mode: 'video' as 'video' | 'voice' | 'text' })
const languages = ref<{ code: Lang; native_name: string }[]>([])
const domains = ref<{ key: string; name: string; requires_secondary_language: boolean }[]>([])
let timer: ReturnType<typeof setTimeout> | null = null
const styles = ref<InterviewStyle[]>([])
const styleName = (k: string) => styles.value.find((s) => s.key === k)?.name[locale.value === 'vi' ? 'vi' : 'en'] ?? k

async function load() {
  error.value = ''
  try {
    if (props.id) {
      loop.value = await ai.onsite(props.id)
      const waiting = ['planning', 'reporting'].includes(loop.value.status) || loop.value.rounds.some((r) => r.question_set_status && !['ready', 'failed'].includes(r.question_set_status))
      if (waiting) timer = setTimeout(load, 2000)
    } else {
      loops.value = await ai.onsites()
      ;[languages.value, domains.value] = await Promise.all([api.meta.languages(), api.meta.domains()])
    }
  } catch (e: any) { error.value = e?.message ?? t('common.error') }
}
onMounted(() => { void load(); api.meta.styles().then((x) => (styles.value = x)).catch(() => {}) })
watch(() => props.id, () => { loop.value = null; void load() })
onBeforeUnmount(() => { if (timer) clearTimeout(timer) })

const needsSecondary = computed(() => domains.value.find((d) => d.key === form.value.domain)?.requires_secondary_language)
async function create() {
  busy.value = true; error.value = ''
  try {
    const f = form.value
    const o = await ai.createOnsite({ cv_id: f.cv_id ?? undefined, jd_id: f.jd_id ?? undefined, domain: f.domain, language: f.language, secondary_language: needsSecondary.value ? f.secondary_language : undefined, max_rounds: f.max_rounds })
    nav.tool('onsite', o.id)
  } catch (e: any) { error.value = e?.message ?? t('common.error') } finally { busy.value = false }
}
async function start(n: number) {
  busy.value = true
  try {
    const r = loop.value!.rounds[n]
    if (r.interview_id && r.status === 'in_progress') return nav.interview(r.interview_id)
    const iv = await ai.startRound(loop.value!.id, n, form.value.mode)
    nav.interview(iv.id)
  } catch (e: any) { error.value = e?.message ?? t('common.error') } finally { busy.value = false }
}
const canStart = (n: number) => loop.value!.rounds.slice(0, n).every((r) => r.status === 'done')
</script>

<template>
  <div class="iq iq-screen">
    <header class="iq-app-hide"><h1>{{ t('ai.onsite.title') }}</h1><p class="iq-muted">{{ t('ai.onsite.subtitle') }}</p></header>
    <p v-if="error" class="iq-error">{{ error }}</p>

    <!-- list + create -->
    <template v-if="!id">
      <section class="iq-card form">
        <div class="grid">
          <DocPicker v-model="form.cv_id" kind="cv" :label="t('prep.cv')" optional preselect />
          <DocPicker v-model="form.jd_id" kind="jd" :label="t('prep.jd')" optional preselect />
          <label class="iq-label">{{ t('prep.domain') }}<select v-model="form.domain" class="iq-select"><option v-for="d in domains" :key="d.key" :value="d.key">{{ t(`domain.${d.key}`) }}</option></select></label>
          <label class="iq-label">{{ t('prep.language') }}<select v-model="form.language" class="iq-select"><option v-for="l in languages" :key="l.code" :value="l.code">{{ l.native_name }}</option></select></label>
          <label v-if="needsSecondary" class="iq-label">{{ t('prep.secondary') }}<select v-model="form.secondary_language" class="iq-select"><option v-for="l in languages" :key="l.code" :value="l.code">{{ l.native_name }}</option></select></label>
          <label class="iq-label">{{ t('ai.onsite.rounds') }}<input v-model.number="form.max_rounds" class="iq-input" type="number" min="1" max="5" /></label>
        </div>
        <button class="iq-btn iq-btn--primary" :disabled="busy || (!form.cv_id && !form.jd_id)" data-test="onsite-create" @click="create"><span v-if="busy" class="iq-spinner" />{{ t('ai.onsite.create') }}</button>
      </section>
      <p v-if="!loops.length" class="iq-muted">{{ t('ai.onsite.empty') }}</p>
      <div class="loops">
        <button v-for="o in loops" :key="o.id" class="iq-card loop-card" @click="nav.tool('onsite', o.id)">
          <div class="iq-row between"><strong>{{ o.blueprint?.company_type || t('ai.onsite.title') }}</strong><span class="iq-pill">{{ t(`ai.onsite.loop.${o.status}`) }}</span></div>
          <span class="iq-faint">{{ fmtDate(o.created_at, locale) }} · {{ o.rounds.length }} {{ t('ai.onsite.rounds').toLowerCase() }} · {{ o.language.toUpperCase() }}</span>
          <div class="mini"><span v-for="r in o.rounds" :key="r.index" :class="r.status" /></div>
        </button>
      </div>
    </template>

    <!-- one loop -->
    <template v-else>
      <div v-if="!loop || loop.status === 'planning'" class="iq-card center"><span class="iq-spinner" /> {{ t('ai.onsite.creating') }}</div>
      <template v-else>
        <section class="iq-card">
          <h2>{{ loop.blueprint.company_type }}</h2>
          <p class="iq-muted">{{ loop.blueprint.summary }}</p>
          <div class="iq-row mode"><span class="iq-faint">{{ t('prep.mode') }}:</span>
            <button v-for="m in (['video', 'voice', 'text'] as const)" :key="m" class="iq-choice sm" :aria-pressed="form.mode === m" @click="form.mode = m">{{ t(`mode.${m}`) }}</button>
          </div>
        </section>
        <ol class="rounds">
          <li v-for="r in loop.rounds" :key="r.index" class="iq-card round" :class="r.status" :data-test="`round-${r.index}`">
            <span class="num">{{ r.index + 1 }}</span>
            <div class="body">
              <strong>{{ r.name }}</strong>
              <span class="iq-muted">{{ r.persona_name }} · {{ r.persona_title }} · {{ styleName(r.style) }}</span>
              <span class="iq-faint">{{ r.focus }}</span>
            </div>
            <div class="act">
              <span v-if="r.score != null" class="score" :class="scoreTone(r.score)">{{ r.score }}</span>
              <span class="iq-pill">{{ t(`ai.onsite.status.${r.status}`) }}</span>
              <button v-if="r.status === 'done' && r.interview_id" class="iq-btn" @click="nav.results(r.interview_id)">{{ t('ai.onsite.results') }}</button>
              <span v-else-if="r.question_set_status !== 'ready'" class="iq-faint"><span class="iq-spinner sm" /> {{ t('ai.onsite.preparing') }}</span>
              <button v-else-if="canStart(r.index)" class="iq-btn iq-btn--primary" :disabled="busy" :data-test="`round-start-${r.index}`" @click="start(r.index)">{{ r.status === 'in_progress' ? t('ai.onsite.resume') : t('ai.onsite.start') }}</button>
              <span v-else class="iq-faint">🔒 {{ t('ai.onsite.locked') }}</span>
            </div>
          </li>
        </ol>
        <div v-if="loop.status === 'reporting'" class="iq-card center"><span class="iq-spinner" /></div>
        <section v-if="loop.report" class="iq-card report" data-test="onsite-report">
          <div class="iq-row">
            <ScoreRing v-if="loop.report.overall_score != null" :score="loop.report.overall_score" />
            <div><h2>{{ t('ai.onsite.report') }}</h2><span class="iq-pill iq-pill--primary">{{ t(`ai.onsite.decision.${loop.report.decision}`) }}</span></div>
          </div>
          <p>{{ loop.report.summary }}</p>
          <div class="cols">
            <div><h3>{{ t('results.strengths') }}</h3><ul><li v-for="x in loop.report.strengths" :key="x">{{ x }}</li></ul></div>
            <div><h3>{{ t('ai.onsite.risks') }}</h3><ul><li v-for="x in loop.report.risks" :key="x">{{ x }}</li></ul></div>
          </div>
          <h3>{{ t('ai.onsite.perRound') }}</h3><ul><li v-for="x in loop.report.per_round" :key="x">{{ x }}</li></ul>
        </section>
      </template>
    </template>
  </div>
</template>

<style scoped>
.between { justify-content: space-between; }
.form { display: flex; flex-direction: column; gap: 14px; }
.form > .iq-btn { align-self: flex-start; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 12px; }
.loops { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 14px; }
.loop-card { text-align: left; font: inherit; color: inherit; cursor: pointer; display: flex; flex-direction: column; gap: 8px; }
.mini { display: flex; gap: 4px; } .mini span { flex: 1; height: 5px; border-radius: 99px; background: var(--iq-border); }
.mini .done { background: var(--iq-success); } .mini .in_progress { background: var(--iq-primary); }
.center { display: flex; gap: 12px; align-items: center; }
.mode { margin-top: 12px; } .sm { padding: 6px 12px; }
.rounds { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 12px; }
.round { display: flex; gap: 16px; align-items: center; }
.round.done { border-color: var(--iq-success); }
.num { width: 36px; height: 36px; flex: none; border-radius: 50%; display: grid; place-items: center; background: var(--iq-primary-50); color: var(--iq-primary-600); font-weight: 800; }
.body { flex: 1; display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.act { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; justify-content: flex-end; }
.score { font-weight: 800; font-size: 18px; } .score.success { color: var(--iq-success); } .score.warn { color: var(--iq-warn); } .score.danger { color: var(--iq-danger); }
.iq-spinner.sm { width: 14px; height: 14px; border-width: 2px; display: inline-block; vertical-align: middle; }
.report { display: flex; flex-direction: column; gap: 12px; }
.report ul { margin: 6px 0 0; padding-left: 20px; }
.cols { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
@media (max-width: 640px) { .round { flex-wrap: wrap; } .act { width: 100%; justify-content: flex-start; } .cols { grid-template-columns: 1fr; } }
</style>
