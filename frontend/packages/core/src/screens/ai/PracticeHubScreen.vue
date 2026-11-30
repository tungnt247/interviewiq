<script setup lang="ts">
// Daily practice: competency mastery (Kalman estimate ± uncertainty), streak, spaced-
// repetition reviews due, today's 10-minute drill, reminder, and the AI tools grid.
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ai, localDay, type Skills } from '@iq/core/api/features'
import { useNav, type ToolName } from '@iq/core/nav'
import { platform } from '@iq/core/platform'
import Sparkline from '@iq/core/components/Sparkline.vue'

const { t } = useI18n()
const nav = useNav()
const skills = ref<Skills | null>(null)
const loading = ref(true)
const error = ref('')
const reminder = ref('20:00')
const reminderOn = ref(false)
const reminderMsg = ref('')

onMounted(async () => {
  try {
    skills.value = await ai.skills(localDay())
    const saved = await platform().storage.get('iq.reminder')
    if (saved) { reminder.value = saved; reminderOn.value = true }
  } catch (e: any) { error.value = e?.message ?? t('common.error') } finally { loading.value = false }
})

const sorted = computed(() => [...(skills.value?.skills ?? [])].sort((a, b) => (a.mastery ?? 99) - (b.mastery ?? 99)))
const pct = (m: number | null) => (m == null ? 0 : Math.round(((m - 1) / 4) * 100))
const tone = (m: number | null) => (m == null ? 'none' : m >= 3.8 ? 'good' : m >= 2.8 ? 'mid' : 'low')

const openDrill = () => nav.tool('drill')

async function toggleReminder() {
  reminderMsg.value = ''
  if (reminderOn.value) { await platform().storage.remove('iq.reminder'); reminderOn.value = false; return }
  const [h, m] = reminder.value.split(':').map(Number)
  const ok = await platform().scheduleDailyReminder(h, m, t('ai.hub.reminderTitle'), t('ai.hub.reminderBody'))
  if (!ok) { reminderMsg.value = t('ai.hub.reminderWeb'); return }
  await platform().storage.set('iq.reminder', reminder.value)
  reminderOn.value = true
  platform().haptic('success')
}

const tools: { key: ToolName; icon: string; label: string }[] = [
  { key: 'sdlc', icon: '🧭', label: 'sdlc' },
  { key: 'stories', icon: '📚', label: 'stories' },
  { key: 'onsite', icon: '🏢', label: 'onsite' },
  { key: 'interp', icon: '🈂️', label: 'interp' },
  { key: 'cvDoctor', icon: '🩺', label: 'cvDoctor' },
  { key: 'selfIntro', icon: '👋', label: 'selfIntro' },
  { key: 'org', icon: '🏫', label: 'org' },
]
</script>

<template>
  <div class="iq iq-screen">
    <header class="iq-app-hide">
      <h1>{{ t('ai.hub.title') }}</h1>
      <p class="iq-muted">{{ t('ai.hub.subtitle') }}</p>
    </header>
    <p v-if="error" class="iq-error">{{ error }}</p>

    <div class="top iq-grid">
      <section class="iq-card drill">
        <div class="iq-row between">
          <h2>⚡ {{ t('ai.hub.drill') }}</h2>
          <span v-if="skills" class="iq-pill iq-pill--warn">🔥 {{ t('ai.hub.days', { n: skills.streak }) }}</span>
        </div>
        <p class="iq-muted">{{ t('ai.hub.drillHint') }}</p>
        <div class="iq-row">
          <span v-if="skills" class="iq-pill iq-pill--primary">{{ t('ai.hub.due') }}: {{ skills.reviews_due }}</span>
        </div>
        <button class="iq-btn iq-btn--primary iq-btn--lg" data-test="start-drill" @click="openDrill">{{ t('ai.hub.startDrill') }} →</button>
      </section>
      <section class="iq-card">
        <h3>⏰ {{ t('ai.hub.reminder') }}</h3>
        <div class="iq-row rem">
          <label class="iq-label">{{ t('ai.hub.reminderAt') }} <input v-model="reminder" class="iq-input" type="time" :disabled="reminderOn" /></label>
          <button class="iq-btn" :class="{ 'iq-btn--primary': !reminderOn }" @click="toggleReminder">{{ reminderOn ? t('common.cancel') : t('common.save') }}</button>
        </div>
        <p v-if="reminderOn" class="iq-faint">{{ t('ai.hub.reminderOn', { time: reminder }) }}</p>
        <p v-if="reminderMsg" class="iq-faint">{{ reminderMsg }}</p>
      </section>
    </div>

    <section class="iq-card">
      <h2>{{ t('ai.hub.mastery') }}</h2>
      <div v-if="loading"><span class="iq-spinner" /></div>
      <p v-else-if="!sorted.some((s) => s.observations)" class="iq-muted">{{ t('ai.hub.noData') }}</p>
      <ul class="skills">
        <li v-for="s in sorted" :key="s.competency" :class="tone(s.mastery)">
          <div class="name">
            <strong>{{ s.name }}</strong>
            <span class="iq-faint">{{ t('ai.hub.obs', { n: s.observations }) }}<template v-if="s.trend"> · {{ s.trend > 0 ? '▲ ' + t('ai.hub.trendUp') : '▼ ' + t('ai.hub.trendDown') }}</template></span>
          </div>
          <div class="bar" :title="s.uncertainty != null ? t('ai.hub.unsure', { n: s.uncertainty }) : ''">
            <span class="fill" :style="{ width: pct(s.mastery) + '%' }" />
            <span v-if="s.mastery != null && s.uncertainty != null" class="band"
              :style="{ left: Math.max(0, pct(s.mastery - s.uncertainty)) + '%', width: Math.min(100, pct(s.mastery + s.uncertainty)) - Math.max(0, pct(s.mastery - s.uncertainty)) + '%' }" />
          </div>
          <span class="val">{{ s.mastery?.toFixed(1) ?? '–' }}</span>
          <Sparkline v-if="s.history.length > 1" :values="s.history" :height="28" class="spark" />
        </li>
      </ul>
    </section>

    <section>
      <h2 class="tools-h">{{ t('ai.hub.tools') }}</h2>
      <div class="tools">
        <button v-for="x in tools" :key="x.key" class="iq-card tool" :data-test="`tool-${x.key}`" @click="nav.tool(x.key)">
          <span class="ico">{{ x.icon }}</span>
          <strong>{{ t(`ai.nav.${x.label}`) }}</strong>
          <span class="iq-faint">{{ t(`ai.hub.toolDesc.${x.label}`) }}</span>
        </button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.top { grid-template-columns: 2fr 1fr; }
.drill { display: flex; flex-direction: column; gap: 12px; background: linear-gradient(135deg, var(--iq-primary-50), var(--iq-surface)); }
.drill .iq-btn { align-self: flex-start; }
.between { justify-content: space-between; }
.rem { align-items: flex-end; margin-top: 10px; }
.rem .iq-label { flex: 1; }
.skills { list-style: none; margin: 14px 0 0; padding: 0; display: flex; flex-direction: column; gap: 12px; }
.skills li { display: grid; grid-template-columns: minmax(140px, 1.2fr) 2fr 40px 90px; gap: 14px; align-items: center; }
.name { display: flex; flex-direction: column; }
.bar { position: relative; height: 10px; border-radius: 99px; background: var(--iq-surface-2); border: 1px solid var(--iq-border); overflow: hidden; }
.fill { position: absolute; inset: 0 auto 0 0; background: var(--iq-faint); border-radius: 99px; }
.band { position: absolute; top: 0; bottom: 0; background: rgb(0 0 0 / .08); }
.good .fill { background: var(--iq-success); } .mid .fill { background: var(--iq-warn); } .low .fill { background: var(--iq-danger); }
.val { font-weight: 700; text-align: right; }
.spark { width: 90px; height: 28px; }
.tools-h { margin-bottom: 12px; }
.tools { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 14px; }
.tool { display: flex; flex-direction: column; gap: 6px; align-items: flex-start; text-align: left; cursor: pointer; font: inherit; color: inherit; transition: border-color .15s, transform .1s; }
.tool:hover { border-color: var(--iq-primary); transform: translateY(-1px); }
.ico { font-size: 26px; }
@media (max-width: 760px) {
  .top { grid-template-columns: 1fr; }
  .skills li { grid-template-columns: 1fr 40px; }
  .skills .bar { grid-column: 1 / -1; grid-row: 2; }
  .spark { display: none; }
}
</style>
