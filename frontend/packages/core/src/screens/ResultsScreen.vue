<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, type Interview, type Turn } from '@iq/core/api/client'
import { useHistoryStore } from '@iq/core/stores/history'
import { useNav } from '@iq/core/nav'
import { fmtDateTime } from '@iq/core/ui/format'
import ScoreRing from '@iq/core/components/ScoreRing.vue'
import CompetencyBars from '@iq/core/components/CompetencyBars.vue'
import AvatarImg from '@iq/core/components/AvatarImg.vue'
import LearningPlanView from '@iq/core/components/LearningPlanView.vue'
import RetakeBox from '@iq/core/components/RetakeBox.vue'
import DeliveryCard from '@iq/core/components/DeliveryCard.vue'
import MentorRequest from '@iq/core/components/MentorRequest.vue'
import { ai, type DeliveryResult, type Retake } from '@iq/core/api/features'

const props = defineProps<{ id: string }>()
const { t, locale } = useI18n()
const nav = useNav()
const history = useHistoryStore()
const interview = ref<(Interview & { turns: Turn[] }) | null>(null)
const error = ref('')
const retakes = ref<Retake[]>([])
const retakesFor = (qid: string) => retakes.value.filter((r) => r.question_id === qid)
const delivery = computed(() => (interview.value?.delivery_metrics ?? null) as DeliveryResult | null)

onMounted(async () => {
  try {
    interview.value = await api.getInterview(props.id)
    await history.loadResults(props.id)
    retakes.value = await ai.retakes(props.id).catch(() => [])
  } catch (e: any) { error.value = e?.message ?? t('common.error') }
})

const ev = computed(() => history.evaluations[props.id])
const plan = computed(() => history.plans[props.id])
const target = computed(() => plan.value?.gaps[0]?.target ?? null)
const competencies = computed(() => Object.entries(ev.value?.competency_scores ?? {})
  .map(([key, c]) => ({ key, name: c.name, score: c.score, target: target.value })))
const signalTone = computed(() => {
  const s = ev.value?.feedback.hiring_signal ?? ''
  return s.includes('yes') ? 'success' : s === 'lean_no' ? 'warn' : 'danger'
})
const comm = computed(() => ev.value?.communication)
const unit = computed(() => (comm.value?.unit === 'char' ? t('results.unitChar') : t('results.unitWord')))
</script>

<template>
  <div class="iq iq-screen res">
    <p v-if="error" class="iq-error">{{ error }}</p>
    <div v-else-if="!ev" class="iq-card waiting"><span class="iq-spinner" /> {{ t('results.waiting') }}</div>
    <div v-else-if="ev.status === 'failed'" class="iq-card iq-error">{{ t('results.failed') }}: {{ ev.error }}</div>
    <template v-else>
      <section class="iq-card hero">
        <ScoreRing :score="ev.overall_score" :size="132" :label="t('results.overall')" />
        <div class="hero-text">
          <div class="iq-row">
            <h1>{{ t('results.title') }}</h1>
            <span class="iq-pill" :class="`iq-pill--${signalTone}`">{{ t(`results.signal.${ev.feedback.hiring_signal}`) }}</span>
          </div>
          <p class="headline">{{ ev.feedback.headline }}</p>
          <span v-if="interview" class="iq-faint">{{ fmtDateTime(interview.created_at, locale) }} · {{ t(`domain.${interview.domain}`) }} · {{ interview.language.toUpperCase() }} · {{ interview.style }}</span>
        </div>
        <div class="hero-side">
          <AvatarImg v-if="interview" :look="interview.interviewer_appearance" id="res" class="hero-avatar" />
          <button class="iq-btn iq-btn--primary" @click="nav.newPractice()">↻ {{ t('results.practiceAgain') }}</button>
        </div>
      </section>

      <div class="cols">
        <section class="iq-card">
          <h2>{{ t('results.competencies') }}</h2>
          <CompetencyBars :items="competencies" class="mt" />
        </section>
        <section v-if="comm" class="iq-card">
          <h2>{{ t('results.communication') }}</h2>
          <div class="metrics mt">
            <div class="metric"><span class="iq-faint">{{ t('results.pace') }}</span>
              <strong>{{ comm.pace_per_min ?? '–' }}</strong>
              <span class="iq-faint">{{ t('results.perMin', { unit }) }}<template v-if="comm.pace_flag"> · {{ t(`results.paceFlag.${comm.pace_flag}`) }}</template></span></div>
            <div class="metric"><span class="iq-faint">{{ t('results.fillers') }}</span><strong>{{ comm.filler_count }}</strong><span class="iq-faint">{{ comm.filler_per_100 }}/100</span></div>
            <div class="metric"><span class="iq-faint">{{ t('results.avgLength') }}</span><strong>{{ comm.avg_answer_length }}</strong><span class="iq-faint">{{ unit }}</span></div>
            <div class="metric"><span class="iq-faint">{{ t('results.talkRatio') }}</span><strong>{{ Math.round(comm.talk_ratio * 100) }}%</strong></div>
          </div>
        </section>
      </div>

      <DeliveryCard v-if="delivery" :m="delivery" />

      <div class="cols3">
        <section class="iq-card fb good"><h3>💪 {{ t('results.strengths') }}</h3><ul><li v-for="s in ev.feedback.strengths" :key="s">{{ s }}</li></ul></section>
        <section class="iq-card fb improve"><h3>🎯 {{ t('results.improvements') }}</h3><ul><li v-for="s in ev.feedback.improvements" :key="s">{{ s }}</li></ul></section>
        <section class="iq-card fb next"><h3>➡ {{ t('results.nextSteps') }}</h3><ul><li v-for="s in ev.feedback.next_steps" :key="s">{{ s }}</li></ul></section>
      </div>

      <section class="iq-card">
        <h2>{{ t('results.perQuestion') }}</h2>
        <details v-for="q in ev.question_scores" :key="q.question_id" class="qd">
          <summary>
            <span class="qscore" :class="q.score >= 4 ? 'ok' : q.score >= 3 ? 'mid' : 'low'">{{ q.score }}</span>
            <span class="qtext">{{ q.question }}</span>
            <span class="iq-pill">{{ q.competency }}</span>
          </summary>
          <div class="qbody">
            <p><strong>{{ t('results.evidence') }}:</strong> <em>“{{ q.evidence }}”</em></p>
            <div v-if="q.strengths.length" class="chips"><span v-for="s in q.strengths" :key="s" class="iq-pill iq-pill--success">✓ {{ s }}</span></div>
            <div v-if="q.improvements.length" class="chips"><span v-for="s in q.improvements" :key="s" class="iq-pill iq-pill--warn">△ {{ s }}</span></div>
            <div v-if="q.better_answer" class="better"><strong>{{ t('results.betterAnswer') }}</strong><p>{{ q.better_answer }}</p></div>
            <div v-if="q.language_notes?.length"><strong>{{ t('results.languageNotes') }}</strong><ul><li v-for="n in q.language_notes" :key="n">{{ n }}</li></ul></div>
            <RetakeBox v-if="interview" :interview-id="id" :question-id="q.question_id" :lang="interview.language" :history="retakesFor(q.question_id)" @done="retakes.push($event)" />
          </div>
        </details>
      </section>

      <section class="iq-card">
        <div v-if="!plan || plan.status !== 'done'" class="waiting"><span class="iq-spinner" /> {{ t('plan.waiting') }}</div>
        <LearningPlanView v-else :plan="plan" />
      </section>

      <MentorRequest :interview-id="id" />

      <section v-if="interview?.turns.length" class="iq-card">
        <details>
          <summary><h2 class="inline">{{ t('results.transcript') }}</h2></summary>
          <div class="transcript">
            <p v-for="tu in interview.turns" :key="tu.seq" :class="tu.role"><strong>{{ tu.role === 'candidate' ? t('interview.you') : '🤖' }}</strong> {{ tu.content }}</p>
          </div>
        </details>
      </section>
    </template>
  </div>
</template>

<style scoped>
.waiting { display: flex; gap: 12px; align-items: center; }
.hero { display: grid; grid-template-columns: auto 1fr auto; gap: 24px; align-items: center; }
.hero-text { display: flex; flex-direction: column; gap: 8px; min-width: 0; }
.headline { font-size: 16px; }
.hero-side { display: flex; flex-direction: column; gap: 10px; align-items: stretch; width: 220px; }
.cols { display: grid; grid-template-columns: 1.3fr 1fr; gap: 16px; }
.cols3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }
.mt { margin-top: 16px; }
.metrics { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.metric { display: flex; flex-direction: column; gap: 2px; padding: 12px; border-radius: 12px; background: var(--iq-surface-2); }
.metric strong { font-size: 24px; }
.fb ul { margin: 10px 0 0; padding-left: 18px; display: flex; flex-direction: column; gap: 6px; }
.fb.good { border-top: 3px solid var(--iq-success); } .fb.improve { border-top: 3px solid var(--iq-warn); } .fb.next { border-top: 3px solid var(--iq-primary); }
.qd { border-top: 1px solid var(--iq-border); }
.qd:first-of-type { margin-top: 12px; }
.qd summary { display: flex; gap: 12px; align-items: center; padding: 12px 0; cursor: pointer; list-style: none; }
.qd summary::-webkit-details-marker { display: none; }
.qscore { flex: none; width: 34px; height: 34px; border-radius: 10px; display: grid; place-items: center; font-weight: 800; color: #fff; }
.qscore.ok { background: var(--iq-success); } .qscore.mid { background: var(--iq-warn); } .qscore.low { background: var(--iq-danger); }
.qtext { flex: 1; min-width: 0; }
.qbody { display: flex; flex-direction: column; gap: 10px; padding: 0 0 16px 46px; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.better { padding: 12px; border-radius: 10px; background: var(--iq-success-50); }
.inline { display: inline; }
.transcript { display: flex; flex-direction: column; gap: 8px; margin-top: 12px; max-height: 480px; overflow: auto; }
.transcript .candidate { padding-left: 16px; border-left: 3px solid var(--iq-primary); }
@media (max-width: 900px) {
  .hero { grid-template-columns: auto 1fr; }
  .hero-side { grid-column: 1 / -1; width: auto; flex-direction: row; }
  .hero-avatar { display: none; }
  .hero-side .iq-btn { flex: 1; }
  .cols, .cols3 { grid-template-columns: 1fr; }
}
@media (max-width: 520px) {
  .hero { grid-template-columns: 1fr; justify-items: center; text-align: center; }
  .hero-text .iq-row { justify-content: center; }
  .qbody { padding-left: 0; }
}
</style>
