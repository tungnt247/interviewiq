<script setup lang="ts">
// Retake one question in place → re-scored with the same rubric, shown before/after.
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ai, type Retake } from '@iq/core/api/features'
import { platform } from '@iq/core/platform'
import MicButton from '@iq/core/components/MicButton.vue'

const props = defineProps<{ interviewId: string; questionId: string; lang: string; history: Retake[] }>()
const emit = defineEmits<{ done: [Retake] }>()
const { t } = useI18n()
const open = ref(false)
const answer = ref('')
const busy = ref(false)
const error = ref('')
const last = ref<Retake | null>(props.history.at(-1) ?? null)

async function submit() {
  busy.value = true; error.value = ''
  try {
    last.value = await ai.retake(props.interviewId, props.questionId, answer.value.trim())
    emit('done', last.value)
    platform().haptic(last.value.result.delta > 0 ? 'success' : 'light')
    open.value = false; answer.value = ''
  } catch (e: any) { error.value = e?.message ?? t('common.error') } finally { busy.value = false }
}
</script>

<template>
  <div class="rt">
    <div v-if="last" class="ba" data-test="retake-result">
      <div><span class="iq-faint">{{ t('ai.retake.before') }}</span><strong>{{ last.previous_score ?? '–' }}</strong></div>
      <span class="arrow">→</span>
      <div><span class="iq-faint">{{ t('ai.retake.after') }}</span><strong>{{ last.score }}</strong></div>
      <span class="iq-pill" :class="last.result.delta > 0 ? 'iq-pill--success' : last.result.delta < 0 ? 'iq-pill--danger' : ''">{{ last.result.delta > 0 ? '+' : '' }}{{ last.result.delta }}</span>
      <span v-if="last.result.resolved.length" class="iq-faint">✓ {{ t('ai.retake.resolved') }}: {{ last.result.resolved.join(' · ') }}</span>
      <p class="iq-muted full">{{ last.result.current.evidence }}</p>
      <ul v-if="last.result.current.improvements.length" class="full"><li v-for="x in last.result.current.improvements" :key="x">{{ x }}</li></ul>
    </div>
    <span v-if="history.length > 1" class="iq-faint">{{ t('ai.retake.history') }}: {{ history.map((h) => h.score).join(' → ') }}</span>
    <button v-if="!open" class="iq-btn sm" data-test="retake-open" @click="open = true">↻ {{ t('ai.retake.button') }}</button>
    <div v-else class="form">
      <textarea v-model="answer" class="iq-textarea" rows="4" data-test="retake-answer" />
      <div class="iq-row">
        <MicButton v-model="answer" :lang="lang" />
        <button class="iq-btn" @click="open = false">{{ t('common.cancel') }}</button>
        <button class="iq-btn iq-btn--primary" :disabled="busy || !answer.trim()" data-test="retake-submit" @click="submit"><span v-if="busy" class="iq-spinner" />{{ t('ai.retake.submit') }}</button>
      </div>
      <p v-if="error" class="iq-error">{{ error }}</p>
    </div>
  </div>
</template>

<style scoped>
.rt { display: flex; flex-direction: column; gap: 10px; padding: 12px; border: 1px dashed var(--iq-border); border-radius: 10px; }
.rt > .iq-btn { align-self: flex-start; }
.sm { min-height: 34px; padding: 0 12px; font-size: 13px; }
.ba { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }
.ba > div { display: flex; flex-direction: column; align-items: center; }
.ba strong { font-size: 22px; }
.arrow { font-size: 20px; color: var(--iq-faint); }
.full { flex-basis: 100%; margin: 0; }
ul.full { padding-left: 20px; }
.form { display: flex; flex-direction: column; gap: 8px; }
</style>
