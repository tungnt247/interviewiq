<script setup lang="ts">
// Q&A tutor scoped to one roadmap task (server keeps it on-topic and won't solve checks).
import { nextTick, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ai } from '@iq/core/api/features'

const props = defineProps<{ interviewId: string; taskKey: string; title: string }>()
const { t } = useI18n()
const msgs = ref<{ role: 'user' | 'assistant'; content: string }[]>([])
const draft = ref('')
const busy = ref(false)
const list = ref<HTMLElement | null>(null)

async function send() {
  const text = draft.value.trim()
  if (!text || busy.value) return
  const history = msgs.value.slice(-10)
  msgs.value.push({ role: 'user', content: text })
  draft.value = ''
  busy.value = true
  try {
    const { reply } = await ai.askTutor(props.interviewId, props.taskKey, text, history)
    msgs.value.push({ role: 'assistant', content: reply })
  } catch (e: any) { msgs.value.push({ role: 'assistant', content: `⚠ ${e?.message ?? t('common.error')}` }) }
  finally { busy.value = false; await nextTick(); list.value?.scrollTo({ top: list.value.scrollHeight }) }
}
</script>

<template>
  <div class="tutor" data-test="tutor">
    <strong>🧑‍🏫 {{ t('ai.tutor.title', { task: title }) }}</strong>
    <span class="iq-faint">{{ t('ai.tutor.hint') }}</span>
    <div ref="list" class="msgs">
      <p v-for="(m, i) in msgs" :key="i" :class="m.role">{{ m.content }}</p>
      <p v-if="busy" class="assistant"><span class="iq-spinner" /></p>
    </div>
    <form class="iq-row" @submit.prevent="send">
      <input v-model="draft" class="iq-input grow" :placeholder="t('ai.tutor.placeholder')" data-test="tutor-input" />
      <button class="iq-btn iq-btn--primary" :disabled="busy || !draft.trim()">{{ t('ai.tutor.send') }}</button>
    </form>
  </div>
</template>

<style scoped>
.tutor { display: flex; flex-direction: column; gap: 8px; padding: 12px; border-radius: 10px; border: 1px solid var(--iq-primary-50); background: var(--iq-surface); }
.msgs { display: flex; flex-direction: column; gap: 8px; max-height: 320px; overflow: auto; }
.msgs p { padding: 8px 12px; border-radius: 12px; white-space: pre-wrap; max-width: 90%; }
.msgs .user { align-self: flex-end; background: var(--iq-primary); color: #fff; }
.msgs .assistant { align-self: flex-start; background: var(--iq-surface-2); }
.grow { flex: 1; }
</style>
