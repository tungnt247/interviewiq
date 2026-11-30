<script setup lang="ts">
// Weekly study plan with roadmap.sh links. A task counts as done only after its mastery
// check is passed (server-verified, plan.progress); without an interview id (preview) the
// plan is read-only.
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { LearningPlan, PlanResource } from '@iq/core/api/client'
import { platform } from '@iq/core/platform'
import TaskQuiz from '@iq/core/components/TaskQuiz.vue'
import TutorChat from '@iq/core/components/TutorChat.vue'

type Progress = Record<string, { verified: boolean; score: number; at: string }>
const props = withDefaults(defineProps<{ plan: LearningPlan & { id?: string; interview_id?: string; progress?: Progress }; showTitle?: boolean }>(), { showTitle: true })
const { t } = useI18n()
const progress = ref<Progress>({ ...(props.plan.progress ?? {}) })
const openPanel = ref<{ key: string; kind: 'quiz' | 'tutor' } | null>(null)

const taskId = (w: number, i: number) => `${w}:${i}`
const verified = (k: string) => !!progress.value[k]?.verified
function togglePanel(key: string, kind: 'quiz' | 'tutor') {
  openPanel.value = openPanel.value?.key === key && openPanel.value.kind === kind ? null : { key, kind }
}
function onPassed(key: string, score: number) {
  progress.value = { ...progress.value, [key]: { verified: true, score, at: new Date().toISOString() } }
  platform().haptic('success')
}
const totalTasks = computed(() => props.plan.plan.weeks.reduce((n, w) => n + w.tasks.length, 0))
const doneCount = computed(() => Object.values(progress.value).filter((p) => p.verified).length)
const pct = computed(() => (totalTasks.value ? Math.round((doneCount.value / totalTasks.value) * 100) : 0))
const open = (url: string | null | undefined) => { if (url) platform().openExternal(url) }
const resLabel = (r: PlanResource) => (r.stage ? `${r.title}` : r.title)
const prioTone = { high: 'danger', medium: 'warn', low: '' } as const
</script>

<template>
  <div class="lp">
    <div class="lp-head">
      <div>
        <h2 v-if="showTitle">{{ t('plan.title') }}</h2>
        <p class="iq-muted">{{ plan.plan.summary }}</p>
      </div>
      <div class="lp-progress">
        <strong>{{ pct }}%</strong>
        <span class="iq-faint">{{ t('ai.quiz.progress', { done: doneCount, total: totalTasks }) }} · {{ t('plan.totalHours', { n: plan.plan.total_hours }) }}</span>
        <div class="bar"><div :style="{ width: `${pct}%` }" /></div>
      </div>
    </div>

    <div v-if="plan.gaps.length" class="iq-stack">
      <h3>{{ t('plan.gaps') }}</h3>
      <div class="gaps">
        <div v-for="g in plan.gaps" :key="g.competency" class="gap">
          <div class="iq-row"><strong>{{ g.name }}</strong>
            <span class="iq-pill" :class="prioTone[g.priority] && `iq-pill--${prioTone[g.priority]}`">{{ t(`plan.priority.${g.priority}`) }}</span></div>
          <span class="iq-faint">{{ t('plan.current') }} {{ g.current }} → {{ t('results.target') }} {{ g.target }}</span>
          <div v-if="g.jd_skills.length" class="chips"><span v-for="s in g.jd_skills" :key="s" class="iq-pill">{{ s }}</span></div>
        </div>
      </div>
    </div>

    <div v-if="plan.plan.roadmaps?.length" class="iq-stack">
      <h3>{{ t('plan.roadmaps') }}</h3>
      <div class="roadmaps">
        <div v-for="r in plan.plan.roadmaps" :key="r.slug" class="rm">
          <div class="rm-top">
            <span class="rm-logo">rm</span>
            <div><strong>{{ r.title }}</strong><div class="chips"><span v-for="s in r.stages" :key="s" class="iq-pill iq-pill--primary">{{ t(`plan.stage.${s}`) }}</span></div></div>
          </div>
          <div class="iq-row">
            <a class="iq-btn" :href="r.url" target="_blank" rel="noopener" @click.prevent="open(r.url)">roadmap.sh ↗</a>
            <a v-if="r.projects_url" class="iq-btn iq-btn--ghost" :href="r.projects_url" target="_blank" rel="noopener" @click.prevent="open(r.projects_url)">{{ t('plan.projects') }} ↗</a>
            <a v-if="r.questions_url" class="iq-btn iq-btn--ghost" :href="r.questions_url" target="_blank" rel="noopener" @click.prevent="open(r.questions_url)">{{ t('plan.questions') }} ↗</a>
          </div>
        </div>
      </div>
      <p class="iq-faint">{{ plan.plan.source_note }}</p>
    </div>

    <ol class="weeks">
      <li v-for="w in plan.plan.weeks" :key="w.week" class="week">
        <div class="week-head"><span class="week-n">{{ t('plan.week', { n: w.week }) }}</span><strong>{{ w.focus }}</strong></div>
        <ul class="tasks">
          <li v-for="(task, i) in w.tasks" :key="i" class="task" :class="{ checked: verified(taskId(w.week, i)) }">
            <span class="check" :aria-pressed="verified(taskId(w.week, i))">✓</span>
            <div class="task-body">
              <div class="iq-row"><strong>{{ task.title }}</strong><span class="iq-faint">{{ t('common.hours', { n: task.est_hours }) }}</span>
                <span v-if="verified(taskId(w.week, i))" class="iq-pill iq-pill--success">{{ t('ai.quiz.verified') }} · {{ Math.round(progress[taskId(w.week, i)].score * 100) }}%</span></div>
              <div v-for="r in task.resources" :key="r.id" class="res">
                <a :href="r.url ?? '#'" target="_blank" rel="noopener" @click.prevent="open(r.url)">{{ r.source === 'roadmap.sh' ? '🗺' : '📘' }} {{ resLabel(r) }}</a>
                <span v-if="r.topics?.length" class="iq-faint"> — {{ r.topics.join(' · ') }}</span>
              </div>
              <p v-if="task.practice" class="iq-faint">🛠 {{ task.practice }}</p>
              <div v-if="plan.interview_id" class="iq-row acts">
                <button v-if="!verified(taskId(w.week, i))" class="iq-btn sm" :data-test="`quiz-${taskId(w.week, i)}`" @click="togglePanel(taskId(w.week, i), 'quiz')">📝 {{ t('ai.quiz.check') }}</button>
                <button class="iq-btn iq-btn--ghost sm" :data-test="`tutor-${taskId(w.week, i)}`" @click="togglePanel(taskId(w.week, i), 'tutor')">💬 {{ t('ai.tutor.ask') }}</button>
              </div>
              <TaskQuiz v-if="plan.interview_id && openPanel?.key === taskId(w.week, i) && openPanel.kind === 'quiz'" :interview-id="plan.interview_id" :task-key="taskId(w.week, i)" @passed="onPassed(taskId(w.week, i), $event)" />
              <TutorChat v-if="plan.interview_id && openPanel?.key === taskId(w.week, i) && openPanel.kind === 'tutor'" :interview-id="plan.interview_id" :task-key="taskId(w.week, i)" :title="task.title" />
            </div>
          </li>
        </ul>
      </li>
    </ol>
    <p v-if="plan.plan.milestone_check" class="milestone">🏁 <strong>{{ t('plan.milestone') }}:</strong> {{ plan.plan.milestone_check }}</p>
  </div>
</template>

<style scoped>
.lp { display: flex; flex-direction: column; gap: 20px; }
.lp-head { display: flex; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
.lp-progress { display: flex; flex-direction: column; gap: 4px; min-width: 200px; }
.lp-progress strong { font-size: 24px; }
.bar { height: 8px; border-radius: 999px; background: var(--iq-surface-2); overflow: hidden; border: 1px solid var(--iq-border); }
.bar div { height: 100%; background: var(--iq-success); transition: width .3s; }
.gaps { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 10px; }
.gap { display: flex; flex-direction: column; gap: 6px; padding: 12px 14px; border: 1px solid var(--iq-border); border-radius: 12px; background: var(--iq-surface-2); }
.chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 4px; }
.roadmaps { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 10px; }
.rm { display: flex; flex-direction: column; gap: 10px; padding: 14px; border: 1px solid var(--iq-border); border-radius: 12px; }
.rm-top { display: flex; gap: 10px; align-items: flex-start; }
.rm-logo { width: 34px; height: 34px; flex: none; border-radius: 9px; display: grid; place-items: center; background: #1A1F2C; color: #FFE066; font-weight: 800; font-size: 12px; }
.rm .iq-btn { min-height: 34px; padding: 0 12px; font-size: 13px; }
.weeks { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 14px; }
.week { border-left: 3px solid var(--iq-primary); padding-left: 16px; }
.week-head { display: flex; gap: 10px; align-items: baseline; margin-bottom: 8px; flex-wrap: wrap; }
.week-n { font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: .05em; color: var(--iq-primary); }
.tasks { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 8px; }
.task { display: flex; gap: 12px; padding: 12px; border: 1px solid var(--iq-border); border-radius: 12px; background: var(--iq-surface); }
.task.checked { background: var(--iq-surface-2); }
.task.checked .res, .task.checked .iq-faint { opacity: .7; }
.task.checked strong { text-decoration: line-through; }
.check { flex: none; width: 26px; height: 26px; border-radius: 8px; border: 2px solid var(--iq-border); background: var(--iq-surface); color: transparent; font-weight: 800; display: grid; place-items: center; }
.acts { margin-top: 6px; gap: 8px; }
.sm { min-height: 32px; padding: 0 12px; font-size: 13px; }
.check[aria-pressed="true"] { background: var(--iq-success); border-color: var(--iq-success); color: #fff; }
.task-body { display: flex; flex-direction: column; gap: 4px; min-width: 0; flex: 1; }
.res { font-size: 14px; }
.res a { text-decoration: none; font-weight: 600; }
.milestone { padding: 12px 14px; border-radius: 12px; background: var(--iq-primary-50); }
</style>
