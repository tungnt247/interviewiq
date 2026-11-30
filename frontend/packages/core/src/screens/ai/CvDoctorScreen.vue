<script setup lang="ts">
// CV Doctor: suggestions grounded in the CV + interview answers (ungrounded ones are dropped
// server-side — the count is shown so the user knows the filter works).
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ai, type CvReview } from '@iq/core/api/features'
import { fmtDate } from '@iq/core/ui/format'
import DocPicker from '@iq/core/components/DocPicker.vue'

const { t, locale } = useI18n()
const cvId = ref<string | null>(null)
const jdId = ref<string | null>(null)
const reviews = ref<CvReview[]>([])
const current = ref<CvReview | null>(null)
const busy = ref(false)
const error = ref('')
const copied = ref<number | null>(null)

onMounted(async () => { try { reviews.value = await ai.cvReviews(); current.value = reviews.value[0] ?? null } catch { /* empty */ } })
async function run() {
  if (!cvId.value) return
  busy.value = true; error.value = ''
  try {
    current.value = await ai.cvDoctor({ cv_id: cvId.value, jd_id: jdId.value ?? undefined, language: locale.value as 'vi' | 'en' })
    reviews.value = [current.value, ...reviews.value]
  } catch (e: any) { error.value = e?.message ?? t('common.error') } finally { busy.value = false }
}
async function copy(i: number, text: string) {
  try { await navigator.clipboard.writeText(text); copied.value = i; setTimeout(() => (copied.value = null), 1500) } catch { /* clipboard blocked */ }
}
const tone = { add: 'success', rewrite: 'primary', remove: 'danger', reorder: 'warn' } as const
</script>

<template>
  <div class="iq iq-screen">
    <header class="iq-app-hide"><h1>{{ t('ai.cv.title') }}</h1><p class="iq-muted">{{ t('ai.cv.subtitle') }}</p></header>
    <section class="iq-card form">
      <div class="grid">
        <DocPicker v-model="cvId" kind="cv" :label="t('ai.cv.cv')" />
        <DocPicker v-model="jdId" kind="jd" :label="t('ai.cv.jd')" optional preselect />
      </div>
      <div class="iq-row">
        <button class="iq-btn iq-btn--primary" :disabled="busy || !cvId" data-test="cv-run" @click="run"><span v-if="busy" class="iq-spinner" />{{ busy ? t('ai.cv.running') : t('ai.cv.run') }}</button>
        <select v-if="reviews.length > 1" class="iq-select auto" :value="current?.id" @change="current = reviews.find((r) => r.id === ($event.target as HTMLSelectElement).value) ?? null">
          <option v-for="r in reviews" :key="r.id" :value="r.id">{{ fmtDate(r.created_at, locale) }} · {{ r.suggestions.length }}</option>
        </select>
      </div>
      <p v-if="error" class="iq-error">{{ error }}</p>
    </section>

    <template v-if="current">
      <section class="iq-card">
        <p>{{ current.summary }}</p>
        <p v-if="current.dropped_ungrounded" class="iq-faint guard">🛡 {{ t('ai.cv.dropped', { n: current.dropped_ungrounded }) }}</p>
      </section>
      <article v-for="(s, i) in current.suggestions" :key="i" class="iq-card sug" data-test="cv-suggestion">
        <div class="iq-row between">
          <div class="iq-row"><span class="iq-pill" :class="`iq-pill--${tone[s.kind]}`">{{ t(`ai.cv.kinds.${s.kind}`) }}</span><strong>{{ s.section }}</strong></div>
          <span v-if="s.jd_requirement" class="iq-faint">{{ t('ai.cv.jdReq') }}: {{ s.jd_requirement }}</span>
        </div>
        <div class="diff">
          <div v-if="s.original" class="old"><span class="iq-faint">{{ t('ai.cv.original') }}</span><p>{{ s.original }}</p></div>
          <div class="new"><span class="iq-faint">{{ t('ai.cv.suggestion') }}</span><p>{{ s.suggestion }}</p>
            <button class="iq-btn iq-btn--ghost copy" @click="copy(i, s.suggestion)">{{ copied === i ? '✓ ' + t('ai.cv.copied') : '⧉ ' + t('ai.cv.copy') }}</button></div>
        </div>
        <p class="ev">🔎 <b>{{ t('ai.cv.evidence') }}</b> ({{ s.source === 'interview' ? t('ai.cv.fromInterview') : t('ai.cv.fromCv') }}): “{{ s.evidence }}”</p>
      </article>
    </template>
  </div>
</template>

<style scoped>
.between { justify-content: space-between; }
.form { display: flex; flex-direction: column; gap: 14px; }
.grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.auto { width: auto; }
.guard { margin-top: 8px; }
.sug { display: flex; flex-direction: column; gap: 12px; }
.diff { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.diff > div { padding: 12px; border-radius: 10px; display: flex; flex-direction: column; gap: 4px; }
.old { background: var(--iq-danger-50); } .old p { text-decoration: line-through; text-decoration-color: rgb(224 49 49 / .4); }
.new { background: var(--iq-success-50); position: relative; }
.copy { align-self: flex-end; min-height: 30px; padding: 0 10px; font-size: 13px; }
.ev { font-size: 14px; color: var(--iq-muted); }
.diff:has(> .new:only-child) { grid-template-columns: 1fr; }
@media (max-width: 640px) { .grid, .diff { grid-template-columns: 1fr; } }
</style>
