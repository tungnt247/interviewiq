<script setup lang="ts">
// Mastery check for a roadmap task: the task only counts as done after passing (≥ 70%).
// Correct answers never reach the client before submission.
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ai, type QuizCheck } from '@iq/core/api/features'
import { platform } from '@iq/core/platform'

const props = defineProps<{ interviewId: string; taskKey: string }>()
const emit = defineEmits<{ passed: [score: number] }>()
const { t } = useI18n()
const check = ref<QuizCheck | null>(null)
const answers = ref<(string | number)[]>([])
const busy = ref(false)
const error = ref('')

async function load() {
  busy.value = true; error.value = ''
  try {
    check.value = await ai.quiz(props.interviewId, props.taskKey)
    answers.value = check.value.quiz.map((q) => (q.kind === 'mcq' ? -1 : ''))
  } catch (e: any) { error.value = e?.message ?? t('common.error') } finally { busy.value = false }
}
onMounted(load)
async function submit() {
  busy.value = true; error.value = ''
  try {
    check.value = await ai.submitQuiz(check.value!.id, answers.value)
    if (check.value.status === 'passed') { platform().haptic('success'); emit('passed', check.value.score ?? 1) }
    else platform().haptic('warning')
  } catch (e: any) { error.value = e?.message ?? t('common.error') } finally { busy.value = false }
}
const grade = (id: string) => check.value?.grading?.find((g) => g.id === id)
const complete = () => answers.value.every((a) => (typeof a === 'number' ? a >= 0 : a.trim().length > 0))
</script>

<template>
  <div class="quiz" data-test="task-quiz">
    <div v-if="busy && !check" class="iq-row"><span class="iq-spinner" /> {{ t('ai.quiz.loading') }}</div>
    <p v-if="error" class="iq-error">{{ error }}</p>
    <template v-if="check">
      <ol>
        <li v-for="(q, i) in check.quiz" :key="q.id" :class="grade(q.id) ? (grade(q.id)!.correct ? 'ok' : 'bad') : ''">
          <p class="prompt">{{ q.prompt }}</p>
          <div v-if="q.kind === 'mcq'" class="opts">
            <label v-for="(o, j) in q.options" :key="j" class="opt" :class="{ right: grade(q.id)?.answer_index === j }">
              <input v-model="answers[i]" type="radio" :name="`${taskKey}-${q.id}`" :value="j" :disabled="!!check.grading" /> {{ o }}
            </label>
          </div>
          <textarea v-else v-model="answers[i] as string" class="iq-textarea" rows="2" :placeholder="t('ai.quiz.short')" :disabled="!!check.grading" />
          <p v-if="grade(q.id)?.feedback" class="iq-faint">{{ grade(q.id)!.feedback }}</p>
        </li>
      </ol>
      <p v-if="check.status === 'passed'" class="pass">✅ {{ t('ai.quiz.pass', { n: Math.round((check.score ?? 0) * 100) }) }}</p>
      <p v-else-if="check.status === 'failed'" class="fail">{{ t('ai.quiz.fail', { n: Math.round((check.score ?? 0) * 100) }) }}</p>
      <div class="iq-row">
        <button v-if="check.status === 'pending'" class="iq-btn iq-btn--primary" :disabled="busy || !complete()" data-test="quiz-submit" @click="submit">{{ t('ai.quiz.submit') }}</button>
        <button v-if="check.status === 'failed'" class="iq-btn" :disabled="busy" @click="load">↻ {{ t('ai.quiz.retry') }}</button>
      </div>
    </template>
  </div>
</template>

<style scoped>
.quiz { display: flex; flex-direction: column; gap: 10px; padding: 12px; border-radius: 10px; background: var(--iq-surface-2); }
ol { margin: 0; padding-left: 20px; display: flex; flex-direction: column; gap: 12px; }
li.ok .prompt { color: var(--iq-success); } li.bad .prompt { color: var(--iq-danger); }
.prompt { font-weight: 600; margin-bottom: 6px; }
.opts { display: flex; flex-direction: column; gap: 4px; }
.opt { display: flex; gap: 8px; align-items: flex-start; font-size: 14px; cursor: pointer; padding: 4px 6px; border-radius: 6px; }
.opt.right { background: var(--iq-success-50); }
.pass { color: var(--iq-success); font-weight: 700; } .fail { color: var(--iq-warn); font-weight: 600; }
</style>
