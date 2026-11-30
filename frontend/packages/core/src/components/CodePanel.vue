<script setup lang="ts">
// Live-coding round: editor + local test run (sandboxed worker) + whiteboard, submitted to
// the interviewer, who then asks about the actual code.
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Question } from '@iq/core/api/client'
import { ai, type CodeReview, type CodeSubmitOut, type RunResult } from '@iq/core/api/features'
import { runTests } from '@iq/core/coding/runner'
import Whiteboard from '@iq/core/components/Whiteboard.vue'

const props = defineProps<{ interviewId: string; question: Question }>()
const emit = defineEmits<{ submitted: [CodeSubmitOut]; close: [] }>()
const { t } = useI18n()
const extra = computed(() => props.question.extra ?? {})
const code = ref<string>(extra.value.starter_code ?? '')
const tab = ref<'editor' | 'whiteboard'>(extra.value.tests?.length || extra.value.starter_code ? 'editor' : 'whiteboard')
const run = ref<RunResult | null>(null)
const review = ref<CodeReview | null>(null)
const busy = ref(false)
const error = ref('')
const wb = ref<InstanceType<typeof Whiteboard> | null>(null)

function onKey(e: KeyboardEvent) {
  if (e.key !== 'Tab') return
  e.preventDefault()
  const el = e.target as HTMLTextAreaElement
  const s = el.selectionStart
  code.value = code.value.slice(0, s) + '  ' + code.value.slice(el.selectionEnd)
  requestAnimationFrame(() => { el.selectionStart = el.selectionEnd = s + 2 })
}
async function runIt() {
  if (!extra.value.tests?.length || !extra.value.function_name) return
  run.value = await runTests(code.value, extra.value.function_name, extra.value.tests)
}
async function submit() {
  busy.value = true; error.value = ''
  try {
    if (extra.value.tests?.length && !run.value) await runIt()
    const out = await ai.submitCode(props.interviewId, {
      question_id: props.question.id, language: extra.value.language ?? 'javascript', code: code.value,
      run_result: run.value ?? undefined, whiteboard_png_b64: wb.value?.snapshot() ?? undefined,
    })
    review.value = out.review
    emit('submitted', out)
  } catch (e: any) { error.value = e?.message ?? t('common.error') } finally { busy.value = false }
}
</script>

<template>
  <div class="cp iq" data-test="code-panel">
    <div class="iq-row head">
      <strong>⌨ {{ t('ai.code.title') }}</strong>
      <div class="tabs">
        <button :aria-pressed="tab === 'editor'" @click="tab = 'editor'">{{ t('ai.code.editor') }}</button>
        <button :aria-pressed="tab === 'whiteboard'" @click="tab = 'whiteboard'">{{ t('ai.code.whiteboard') }}</button>
      </div>
      <button class="iq-btn iq-btn--ghost close" @click="emit('close')">✕</button>
    </div>
    <p class="q">{{ question.text }}</p>
    <textarea v-show="tab === 'editor'" v-model="code" class="editor" spellcheck="false" autocapitalize="off" data-test="code-editor" @keydown="onKey" />
    <Whiteboard v-show="tab === 'whiteboard'" ref="wb" class="board" />
    <div v-if="run" class="run" :class="run.passed === run.total && !run.error ? 'ok' : 'bad'" data-test="code-run">
      <strong>{{ run.error === 'timeout' ? t('ai.code.timeout') : t('ai.code.passed', { p: run.passed, t: run.total }) }}</strong>
      <span v-if="run.error && run.error !== 'timeout'" class="mono">{{ run.error }}</span>
      <ul><li v-for="(r, i) in run.results" :key="i" class="mono">{{ r.ok ? '✓' : '✗' }} f({{ JSON.stringify(r.args).slice(1, -1) }}) → {{ r.error ?? JSON.stringify(r.got) }} <span v-if="!r.ok">(≠ {{ JSON.stringify(r.expected) }})</span></li></ul>
    </div>
    <div class="iq-row actions">
      <button v-if="extra.tests?.length" class="iq-btn" data-test="code-run-btn" @click="runIt">{{ t('ai.code.run') }}</button>
      <button class="iq-btn iq-btn--primary" :disabled="busy" data-test="code-submit" @click="submit"><span v-if="busy" class="iq-spinner" />{{ t('ai.code.submit') }}</button>
    </div>
    <p v-if="error" class="iq-error">{{ error }}</p>
    <div v-if="review" class="review" data-test="code-review">
      <strong>{{ t('ai.code.review') }}</strong>
      <div class="iq-row"><span class="iq-pill">{{ t('ai.code.correctness') }} {{ review.correctness }}/5</span><span class="iq-pill">{{ t('ai.code.readability') }} {{ review.readability }}/5</span><span class="iq-pill">{{ review.complexity }}</span></div>
      <p>{{ review.summary }}</p>
      <ul v-if="review.bugs.length"><li v-for="b in review.bugs" :key="b">🐞 {{ b }}</li></ul>
      <ul v-if="review.edge_cases.length"><li v-for="b in review.edge_cases" :key="b">⚠ {{ b }}</li></ul>
    </div>
  </div>
</template>

<style scoped>
.cp { display: flex; flex-direction: column; gap: 10px; padding: 14px; background: var(--iq-surface); color: var(--iq-text); height: 100%; overflow: auto; }
.head { justify-content: space-between; }
.tabs { display: inline-flex; border: 1px solid var(--iq-border); border-radius: 10px; overflow: hidden; }
.tabs button { border: 0; background: transparent; padding: 6px 12px; font: 600 13px var(--iq-font); cursor: pointer; color: var(--iq-muted); }
.tabs button[aria-pressed="true"] { background: var(--iq-primary); color: #fff; }
.close { min-height: 32px; padding: 0 10px; }
.q { font-size: 14px; color: var(--iq-muted); }
.editor { flex: 1; min-height: 260px; resize: vertical; font: 13.5px/1.55 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; padding: 12px; border-radius: 10px; border: 1px solid #262B36; background: #0F1320; color: #E6EAF2; tab-size: 2; }
.board { flex: 1; }
.run { padding: 10px 12px; border-radius: 10px; font-size: 13px; }
.run.ok { background: var(--iq-success-50); } .run.bad { background: var(--iq-danger-50); }
.run ul { margin: 6px 0 0; padding-left: 4px; list-style: none; }
.mono { font-family: ui-monospace, Menlo, Consolas, monospace; }
.actions { justify-content: flex-end; }
.review { display: flex; flex-direction: column; gap: 8px; padding: 12px; border-radius: 10px; background: var(--iq-primary-50); }
.review ul { margin: 0; padding-left: 18px; }
</style>
