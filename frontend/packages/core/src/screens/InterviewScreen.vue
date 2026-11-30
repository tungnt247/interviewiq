<script setup lang="ts">
// Loads the interview, then hands off to the text (SSE) or video/voice (LiveKit) room.
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, type Interview, type Interviewer, type Question, type Turn } from '@iq/core/api/client'
import TextInterview from '@iq/core/screens/interview/TextInterview.vue'
import VideoInterview from '@iq/core/screens/interview/VideoInterview.vue'

const props = defineProps<{ id: string }>()
const { t } = useI18n()
const interview = ref<(Interview & { turns: Turn[] }) | null>(null)
const total = ref(0)
const persona = ref<Interviewer | null>(null)
const experts = ref<Interviewer[]>([])
const questions = ref<Question[]>([])
const error = ref('')

onMounted(async () => {
  try {
    const iv = await api.getInterview(props.id)
    const [qs, experts_] = await Promise.all([api.getQuestionSet(iv.question_set_id), api.meta.interviewers(iv.domain, iv.language)])
    total.value = qs.questions.length
    questions.value = qs.questions
    experts.value = experts_
    persona.value = experts_.find((p) => p.key === iv.persona) ?? null
    interview.value = iv
  } catch (e: any) { error.value = e?.message ?? t('common.error') }
})
</script>

<template>
  <div class="iq interview-shell">
    <p v-if="error" class="iq-error pad">{{ error }}</p>
    <div v-else-if="!interview" class="center"><span class="iq-spinner" /></div>
    <TextInterview v-else-if="interview.mode === 'text'" :interview="interview" :total="total" :persona="persona" :experts="experts" :questions="questions" />
    <VideoInterview v-else :interview="interview" :total="total" :persona="persona" :experts="experts" :questions="questions" />
  </div>
</template>

<style scoped>
.interview-shell { height: 100%; min-height: 0; display: flex; flex-direction: column; background: var(--iq-bg); }
.center { flex: 1; display: grid; place-items: center; }
.pad { padding: 24px; }
</style>
