<script setup lang="ts">
// Latest learning plan (from the most recent scored interview).
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, type Interview, type LearningPlan } from '@iq/core/api/client'
import { useNav } from '@iq/core/nav'
import { fmtDate } from '@iq/core/ui/format'
import LearningPlanView from '@iq/core/components/LearningPlanView.vue'

const { t, locale } = useI18n()
const nav = useNav()
const scored = ref<Interview[]>([])
const selected = ref<string | null>(null)
const plan = ref<LearningPlan | null>(null)
const loading = ref(true)

onMounted(async () => {
  try {
    scored.value = (await api.listInterviews(undefined, 50)).filter((i) => i.status === 'evaluated')
    if (scored.value.length) await pick(scored.value[0].id)
  } finally { loading.value = false }
})
async function pick(id: string) {
  selected.value = id
  plan.value = null
  try { plan.value = await api.getLearningPlan(id) } catch { plan.value = null }
}
const options = computed(() => scored.value.map((i) => ({ id: i.id, label: `${fmtDate(i.created_at, locale.value)} · ${i.overall_score ?? '–'}/100 · ${i.language.toUpperCase()}` })))
</script>

<template>
  <div class="iq iq-screen">
    <div class="iq-row head">
      <h1 class="iq-app-hide">{{ t('plan.title') }}</h1>
      <select v-if="options.length > 1" class="iq-select pick" :value="selected" @change="pick(($event.target as HTMLSelectElement).value)">
        <option v-for="o in options" :key="o.id" :value="o.id">{{ t('plan.fromInterview', { date: o.label }) }}</option>
      </select>
    </div>
    <div v-if="loading" class="iq-card"><span class="iq-spinner" /></div>
    <div v-else-if="!scored.length" class="iq-card empty">
      <p class="iq-muted">{{ t('plan.none') }}</p>
      <button class="iq-btn iq-btn--primary" @click="nav.newPractice()">{{ t('dashboard.newPractice') }}</button>
    </div>
    <section v-else-if="plan" class="iq-card"><LearningPlanView :plan="plan" :show-title="false" /></section>
    <div v-else class="iq-card"><span class="iq-spinner" /></div>
  </div>
</template>

<style scoped>
.head { justify-content: space-between; }
.pick { width: auto; max-width: 100%; }
.empty { display: flex; flex-direction: column; gap: 12px; align-items: flex-start; }
</style>
