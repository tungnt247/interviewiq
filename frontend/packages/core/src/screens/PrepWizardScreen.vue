<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useNav } from '@iq/core/nav'
import { STEPS, usePrepStore, type Step } from '@iq/core/stores/prep'
import { useAppearanceStore } from '@iq/core/stores/appearance'
import type { Lang } from '@iq/core/api/client'
import type { CandidateAppearance, InterviewerAppearance } from '@iq/core/avatar/spec'
import FileDrop from '@iq/core/components/FileDrop.vue'
import AvatarImg from '@iq/core/components/AvatarImg.vue'
import ScoreRing from '@iq/core/components/ScoreRing.vue'
import AppearanceEditor from '@iq/core/components/AppearanceEditor.vue'

const { t, locale } = useI18n()
const nav = useNav()
const prep = usePrepStore()
const looks = useAppearanceStore()
const lang = computed(() => (locale.value === 'vi' ? 'vi' : 'en') as 'vi' | 'en')
const starting = ref(false)
const showLooks = ref(false)

onMounted(async () => { prep.reset(); await prep.loadMeta() })
watch(() => [prep.domain, prep.language], () => prep.loadInterviewers(), { immediate: true })

const canNext = computed(() => ({
  docs: prep.canLeaveDocs, setup: !!prep.language && (!prep.domainInfo?.requires_secondary_language || !!prep.secondaryLanguage),
  expert: true, style: true, review: true,
} as Record<Step, boolean>)[prep.step])
const MODES = ['video', 'voice', 'text'] as const
const MODE_ICON = { video: '🎥', voice: '🎙', text: '💬' }

function next() {
  const i = prep.stepIndex
  if (prep.step === 'style') return void prep.generate()
  prep.go(STEPS[i + 1])
}
function back() { prep.stepIndex > 0 ? prep.go(STEPS[prep.stepIndex - 1]) : nav.back() }

const reviewPersona = computed(() => prep.interviewers.find((p) => p.key === prep.questionSet?.persona))
const reviewStyle = computed(() => prep.styles.find((s) => s.key === prep.questionSet?.style))

async function openLooks() {
  if (!looks.options) await looks.load()
  if (reviewPersona.value) looks.editInterviewer(reviewPersona.value.key, prep.interviewerLook ?? reviewPersona.value.appearance)
  if (prep.candidateLook) looks.candidate = structuredClone(prep.candidateLook)
  showLooks.value = true
}
function onLooks(p: { interviewer?: InterviewerAppearance; candidate?: CandidateAppearance }) {
  if (p.interviewer) prep.interviewerLook = p.interviewer
  if (p.candidate) prep.candidateLook = p.candidate
  showLooks.value = false
}
async function start() {
  starting.value = true
  try { const iv = await prep.startInterview(); nav.interview(iv.id) }
  catch (e: any) { prep.error = e?.message ?? String(e) }
  finally { starting.value = false }
}
const dots = (n: number) => '●'.repeat(n) + '○'.repeat(5 - n)
</script>

<template>
  <div class="iq iq-screen wiz">
    <header class="wiz-head">
      <h1 class="iq-app-hide">{{ t('prep.title') }}</h1>
      <ol class="steps">
        <li v-for="(s, i) in STEPS" :key="s" :class="{ active: prep.step === s, done: i < prep.stepIndex }">
          <span class="num">{{ i < prep.stepIndex ? '✓' : i + 1 }}</span><span class="lbl">{{ t(`prep.steps.${s}`) }}</span>
        </li>
      </ol>
    </header>

    <!-- 1. documents -->
    <section v-if="prep.step === 'docs'" class="grid2">
      <FileDrop :title="t('prep.cv')" :doc="prep.cv" :busy="prep.uploading.cv" :error="prep.uploadError.cv" @file="prep.upload('cv', $event)" @clear="prep.clear('cv')" />
      <FileDrop :title="t('prep.jd')" :doc="prep.jd" :busy="prep.uploading.jd" :error="prep.uploadError.jd" @file="prep.upload('jd', $event)" @clear="prep.clear('jd')" />
      <p v-if="!prep.canLeaveDocs" class="iq-faint span2">{{ t('prep.needOne') }}</p>
    </section>

    <!-- 2. setup -->
    <section v-else-if="prep.step === 'setup'" class="iq-card iq-stack">
      <h3>{{ t('prep.domain') }}</h3>
      <div class="choices">
        <button v-for="d in prep.domains" :key="d.key" class="iq-choice" :aria-pressed="prep.domain === d.key" @click="prep.setDomain(d.key)">
          <strong>{{ t(`domain.${d.key}`) }}</strong>
          <span class="iq-faint">{{ d.competencies.slice(0, 3).map((c) => c.name).join(' · ') }}</span>
        </button>
      </div>
      <div class="grid3">
        <label class="iq-label">{{ t('prep.language') }}
          <select v-model="prep.language" class="iq-select">
            <option v-for="l in prep.languages" :key="l.code" :value="l.code">{{ l.native_name }}</option>
          </select>
        </label>
        <label v-if="prep.domainInfo?.requires_secondary_language" class="iq-label">{{ t('prep.secondary') }}
          <select v-model="prep.secondaryLanguage" class="iq-select">
            <option v-for="l in prep.languages.filter((x) => x.code !== prep.language)" :key="l.code" :value="l.code as Lang">{{ l.native_name }}</option>
          </select>
        </label>
        <label class="iq-label">{{ t('prep.level') }}
          <select v-model="prep.level" class="iq-select">
            <option :value="null">{{ t('prep.levelAuto') }}</option>
            <option v-for="lv in prep.domainInfo?.levels ?? []" :key="lv" :value="lv">{{ lv }}</option>
          </select>
        </label>
      </div>
      <label class="iq-label">{{ t('prep.count') }}: {{ prep.questionCount }}
        <input v-model.number="prep.questionCount" type="range" min="3" max="20">
      </label>
      <h3>{{ t('prep.mode') }}</h3>
      <div class="choices">
        <button v-for="m in MODES" :key="m" class="iq-choice mode" :aria-pressed="prep.mode === m" @click="prep.mode = m">
          <span class="mode-ico">{{ MODE_ICON[m] }}</span><strong>{{ t(`mode.${m}`) }}</strong>
        </button>
      </div>
    </section>

    <!-- 3. interviewer expert -->
    <section v-else-if="prep.step === 'expert'" class="experts">
      <button class="iq-choice expert auto" :aria-pressed="prep.persona === null" @click="prep.persona = null">
        <div class="auto-ico">✨</div>
        <strong>{{ t('prep.expertAuto') }}</strong>
        <span class="iq-faint">{{ t('prep.expertAutoHint') }}</span>
      </button>
      <button v-for="p in prep.interviewers" :key="p.key" class="iq-choice expert" :aria-pressed="prep.persona === p.key" @click="prep.persona = p.key">
        <AvatarImg :look="p.appearance" :id="`pk-${p.key}`" />
        <div class="expert-body">
          <strong>{{ p.name }}</strong>
          <span class="iq-muted">{{ p.title }}</span>
          <p class="iq-faint clamp">{{ p.expertise }}</p>
          <div class="chips">
            <span v-for="lv in p.recommended_levels" :key="lv" class="iq-pill iq-pill--primary">{{ lv }}</span>
            <span class="iq-pill">{{ prep.styles.find((s) => s.key === p.default_style)?.name[lang] }}</span>
          </div>
        </div>
      </button>
    </section>

    <!-- 4. style -->
    <section v-else-if="prep.step === 'style'" class="styles">
      <button class="iq-choice" :aria-pressed="prep.style === null" @click="prep.style = null">
        <strong>{{ t('prep.styleDefault') }}</strong>
        <span class="iq-faint">{{ prep.selectedInterviewer ? prep.styles.find((s) => s.key === prep.selectedInterviewer!.default_style)?.name[lang] : t('common.auto') }}</span>
      </button>
      <button v-for="s in prep.styles" :key="s.key" class="iq-choice style" :aria-pressed="prep.style === s.key" @click="prep.style = s.key">
        <div class="iq-row"><strong>{{ s.name[lang] }}</strong><span v-if="s.tags.includes('intense')" class="iq-pill iq-pill--warn">⚡</span></div>
        <p class="iq-muted small">{{ s.description[lang] }}</p>
        <div class="chips">
          <span class="iq-pill">{{ t('prep.followUps', { min: s.follow_ups.min, max: s.follow_ups.max }) }}</span>
          <span v-if="s.hints" class="iq-pill iq-pill--success">{{ t('prep.hints') }}</span>
          <span v-if="s.question_count_multiplier !== 1" class="iq-pill">{{ t('prep.countMul', { n: s.question_count_multiplier }) }}</span>
        </div>
      </button>
    </section>

    <!-- 5. review -->
    <section v-else-if="prep.step === 'review' && prep.questionSet" class="review">
      <div class="iq-card review-top">
        <AvatarImg :look="prep.interviewerLook ?? reviewPersona?.appearance" id="review" class="review-avatar" />
        <div class="iq-stack">
          <div>
            <h2>{{ reviewPersona?.name }}</h2>
            <span class="iq-muted">{{ reviewPersona?.title }} · {{ reviewStyle?.name[lang] }} · {{ t(`mode.${prep.mode}`) }}</span>
          </div>
          <div v-if="prep.questionSet.match_analysis" class="iq-row match">
            <ScoreRing :score="prep.questionSet.match_analysis.fit_score" :size="84" :label="t('prep.fit')" />
            <div class="iq-stack">
              <div class="chips"><span class="iq-faint">{{ t('prep.matched') }}:</span>
                <span v-for="s in prep.questionSet.match_analysis.matched_skills" :key="s" class="iq-pill iq-pill--success">{{ s }}</span></div>
              <div class="chips"><span class="iq-faint">{{ t('prep.missing') }}:</span>
                <span v-for="s in prep.questionSet.match_analysis.missing_skills" :key="s" class="iq-pill iq-pill--danger">{{ s }}</span></div>
            </div>
          </div>
          <div class="panel" data-test="panel-picker">
            <span class="iq-faint">👥 {{ t('ai.panel.title') }} — {{ t('ai.panel.hint') }}</span>
            <div class="chips">
              <button v-for="p in prep.interviewers.filter((x) => x.key !== prep.questionSet?.persona)" :key="p.key" class="iq-choice pchip"
                      :aria-pressed="prep.panel.includes(p.key)" :disabled="!prep.panel.includes(p.key) && prep.panel.length >= 2" @click="prep.togglePanel(p.key)">
                <AvatarImg :look="p.appearance" :id="`pp-${p.key}`" round :size="26" /> {{ p.name }}
              </button>
            </div>
          </div>
          <div class="iq-row">
            <button v-if="prep.mode !== 'text'" class="iq-btn" @click="openLooks">🎨 {{ t('prep.appearance') }}</button>
            <button class="iq-btn iq-btn--primary iq-btn--lg" :disabled="starting" @click="start">▶ {{ t('prep.start') }}</button>
          </div>
        </div>
      </div>
      <ol class="iq-card questions">
        <li v-for="q in prep.questionSet.questions" :key="q.id">
          <div class="q-meta">
            <span class="iq-pill iq-pill--primary">{{ q.type }}</span>
            <span class="iq-pill">{{ q.competency }}</span>
            <span class="dots" :title="t('prep.difficulty')">{{ dots(q.difficulty) }}</span>
          </div>
          <p>{{ q.text }}</p>
          <p v-if="q.extra?.source_text" class="source">“{{ q.extra.source_text }}”</p>
        </li>
      </ol>
    </section>

    <div v-if="prep.generating" class="iq-card generating"><span class="iq-spinner" /> {{ t('prep.generating') }}</div>
    <p v-if="prep.error" class="iq-error">{{ prep.error }}</p>

    <footer v-if="prep.step !== 'review'" class="wiz-foot">
      <button class="iq-btn" @click="back">← {{ t('common.back') }}</button>
      <button class="iq-btn iq-btn--primary" :disabled="!canNext || prep.generating" @click="next">
        {{ prep.step === 'style' ? t('prep.generate') : t('common.next') }} →
      </button>
    </footer>

    <div v-if="showLooks" class="sheet" @click.self="showLooks = false">
      <div class="sheet-body iq-card">
        <button class="iq-btn iq-btn--ghost close" @click="showLooks = false">✕</button>
        <AppearanceEditor :lang="lang" @apply="onLooks" />
      </div>
    </div>
  </div>
</template>

<style scoped>
.wiz-head { display: flex; flex-direction: column; gap: 14px; }
.steps { list-style: none; display: flex; gap: 6px; padding: 0; margin: 0; overflow-x: auto; }
.steps li { display: flex; align-items: center; gap: 8px; padding: 6px 12px 6px 6px; border-radius: 999px; color: var(--iq-faint); font-weight: 600; font-size: 14px; white-space: nowrap; }
.steps .num { width: 26px; height: 26px; border-radius: 50%; display: grid; place-items: center; background: var(--iq-surface); border: 1px solid var(--iq-border); font-size: 13px; }
.steps li.active { color: var(--iq-primary); background: var(--iq-primary-50); }
.steps li.active .num { background: var(--iq-primary); border-color: var(--iq-primary); color: #fff; }
.steps li.done { color: var(--iq-success); }
.steps li.done .num { background: var(--iq-success-50); border-color: transparent; }
.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.span2 { grid-column: 1 / -1; }
.grid3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
.choices { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 10px; }
.choices .iq-choice { display: flex; flex-direction: column; gap: 4px; }
.iq-choice.mode { flex-direction: row; align-items: center; gap: 10px; }
.mode-ico { font-size: 22px; }
.experts { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 14px; }
.expert { display: flex; flex-direction: column; gap: 10px; padding: 10px; }
.expert-body { display: flex; flex-direction: column; gap: 4px; padding: 0 4px 4px; }
.expert.auto { justify-content: center; align-items: center; text-align: center; min-height: 220px; background: linear-gradient(160deg, var(--iq-primary-50), var(--iq-surface)); }
.auto-ico { font-size: 34px; }
.clamp { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.styles { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; }
.styles .iq-choice { display: flex; flex-direction: column; gap: 8px; }
.small { font-size: 14px; }
.review { display: flex; flex-direction: column; gap: 16px; }
.review-top { display: grid; grid-template-columns: minmax(220px, 360px) 1fr; gap: 20px; align-items: center; }
.review-avatar { box-shadow: var(--iq-shadow); }
.panel { display: flex; flex-direction: column; gap: 8px; }
.pchip { display: inline-flex; gap: 6px; align-items: center; padding: 4px 12px 4px 4px; border-radius: 99px; font-size: 13px; }
.pchip:disabled { opacity: .45; cursor: not-allowed; }
.match { align-items: center; gap: 16px; }
.questions { list-style: none; margin: 0; display: flex; flex-direction: column; gap: 0; counter-reset: q; }
.questions li { padding: 14px 0 14px 40px; position: relative; counter-increment: q; }
.questions li + li { border-top: 1px solid var(--iq-border); }
.questions li::before { content: counter(q); position: absolute; left: 0; top: 14px; width: 28px; height: 28px; border-radius: 8px; display: grid; place-items: center; background: var(--iq-surface-2); font-weight: 700; font-size: 13px; color: var(--iq-muted); }
.q-meta { display: flex; gap: 6px; align-items: center; margin-bottom: 6px; flex-wrap: wrap; }
.dots { color: var(--iq-warn); letter-spacing: 1px; font-size: 12px; }
.source { margin-top: 6px; padding: 8px 12px; border-left: 3px solid var(--iq-primary); background: var(--iq-primary-50); border-radius: 6px; }
.generating { display: flex; align-items: center; gap: 12px; }
.wiz-foot { position: sticky; bottom: 0; display: flex; justify-content: space-between; gap: 12px; padding: 12px 0 calc(12px + var(--iq-safe-bottom)); background: linear-gradient(transparent, var(--iq-bg) 30%); }
.sheet { position: fixed; inset: 0; z-index: 50; background: rgb(15 20 30 / .45); display: grid; place-items: center; padding: 16px; }
.sheet-body { position: relative; width: min(1100px, 100%); max-height: 92vh; overflow: auto; }
.close { position: absolute; top: 8px; right: 8px; z-index: 1; }
@media (max-width: 760px) {
  .grid2, .grid3, .review-top { grid-template-columns: 1fr; }
  .steps .lbl { display: none; }
  .steps li.active .lbl { display: inline; }
  .sheet { padding: 0; place-items: end stretch; }
  .sheet-body { max-height: 94vh; border-radius: 18px 18px 0 0; padding-bottom: calc(20px + var(--iq-safe-bottom)); }
}
</style>
