<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useNav } from '@iq/core/nav'
import { useHistoryStore } from '@iq/core/stores/history'
import { useSessionStore } from '@iq/core/stores/session'
import { fmtDate, scoreTone, statusTone } from '@iq/core/ui/format'
import AvatarImg from '@iq/core/components/AvatarImg.vue'
import Sparkline from '@iq/core/components/Sparkline.vue'
import { ai, localDay, type Skills } from '@iq/core/api/features'

const { t, locale } = useI18n()
const nav = useNav()
const history = useHistoryStore()
const session = useSessionStore()

const skills = ref<Skills | null>(null)
onMounted(() => { void history.refresh(); ai.skills(localDay()).then((s) => (skills.value = s)).catch(() => {}) })

const scored = computed(() => history.items.filter((i) => i.overall_score != null))
const trend = computed(() => [...scored.value].reverse().map((i) => i.overall_score!))
const avg = computed(() => (scored.value.length ? Math.round(scored.value.reduce((s, i) => s + i.overall_score!, 0) / scored.value.length) : null))
const latest = computed(() => scored.value[0]?.overall_score ?? null)
const delta = computed(() => (trend.value.length > 1 ? trend.value.at(-1)! - trend.value.at(-2)! : null))
const name = computed(() => (session.userId ?? '').split('@')[0])

function open(i: (typeof history.items)[number]) {
  if (['created', 'live'].includes(i.status)) nav.interview(i.id)
  else nav.results(i.id)
}
async function remove(id: string) {
  if (confirm(t('common.confirmDelete'))) await history.remove(id)
}
</script>

<template>
  <div class="iq iq-screen dash">
    <header class="dash-head">
      <div>
        <h1>{{ t('dashboard.hello', { name }) }}</h1>
        <p class="iq-muted">{{ t('dashboard.subtitle') }}</p>
      </div>
      <button class="iq-btn iq-btn--primary iq-btn--lg" @click="nav.newPractice()">＋ {{ t('dashboard.newPractice') }}</button>
    </header>

    <section class="stats">
      <div class="iq-card stat"><span class="iq-faint">{{ t('dashboard.sessions') }}</span><strong>{{ history.items.length }}</strong></div>
      <div class="iq-card stat"><span class="iq-faint">{{ t('dashboard.avgScore') }}</span><strong>{{ avg ?? '–' }}</strong></div>
      <div class="iq-card stat">
        <span class="iq-faint">{{ t('dashboard.lastScore') }}</span>
        <strong :class="`tone-${scoreTone(latest)}`">{{ latest ?? '–' }}
          <small v-if="delta != null" :class="delta >= 0 ? 'up' : 'down'">{{ delta >= 0 ? '▲' : '▼' }} {{ Math.abs(delta) }}</small>
        </strong>
      </div>
      <div class="iq-card stat spark-card">
        <span class="iq-faint">{{ t('dashboard.progress') }}</span>
        <Sparkline v-if="trend.length" :values="trend" :height="56" />
        <strong v-else>–</strong>
      </div>
    </section>

    <section class="iq-card daily" data-test="daily-card">
      <div>
        <h2>⚡ {{ t('ai.hub.drill') }}</h2>
        <p class="iq-muted">{{ t('ai.hub.drillHint') }}</p>
      </div>
      <div class="iq-row">
        <span v-if="skills" class="iq-pill iq-pill--warn">🔥 {{ t('ai.hub.days', { n: skills.streak }) }}</span>
        <span v-if="skills" class="iq-pill iq-pill--primary">{{ t('ai.hub.due') }}: {{ skills.reviews_due }}</span>
        <button class="iq-btn iq-btn--primary" @click="nav.tool('drill')">{{ t('ai.hub.startDrill') }} →</button>
        <button class="iq-btn" @click="nav.tool('hub')">{{ t('ai.hub.tools') }}</button>
      </div>
    </section>

    <section class="iq-card list-card">
      <h2>{{ t('dashboard.recent') }}</h2>
      <div v-if="history.loading && !history.items.length" class="center"><span class="iq-spinner" /></div>
      <div v-else-if="!history.items.length" class="empty">
        <div class="empty-icon">🎯</div>
        <h3>{{ t('dashboard.empty') }}</h3>
        <p class="iq-muted">{{ t('dashboard.emptyHint') }}</p>
        <button class="iq-btn iq-btn--primary" @click="nav.newPractice()">{{ t('dashboard.newPractice') }}</button>
      </div>
      <ul v-else class="rows">
        <li v-for="i in history.items" :key="i.id" class="row" @click="open(i)">
          <AvatarImg :look="i.interviewer_appearance" :id="i.id" round :size="48" />
          <div class="row-main">
            <div class="row-title">
              <strong>{{ t(`domain.${i.domain}`) }}</strong>
              <span class="iq-pill">{{ i.language.toUpperCase() }}{{ i.secondary_language ? ` → ${i.secondary_language.toUpperCase()}` : '' }}</span>
              <span class="iq-pill">{{ t(`mode.${i.mode}`) }}</span>
            </div>
            <span class="iq-faint">{{ fmtDate(i.created_at, locale) }} · {{ i.style }}</span>
          </div>
          <span class="iq-pill" :class="statusTone(i.status) && `iq-pill--${statusTone(i.status)}`">{{ t(`status.${i.status}`) }}</span>
          <strong class="row-score" :class="`tone-${scoreTone(i.overall_score)}`">{{ i.overall_score ?? '–' }}</strong>
          <button class="iq-btn iq-btn--ghost del" :title="t('common.delete')" @click.stop="remove(i.id)">🗑</button>
        </li>
      </ul>
      <button v-if="history.hasMore && history.items.length" class="iq-btn" :disabled="history.loading" @click="history.loadMore()">{{ t('dashboard.loadMore') }}</button>
    </section>
  </div>
</template>

<style scoped>
.daily { display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap; background: linear-gradient(135deg, var(--iq-primary-50), var(--iq-surface)); }
.dash-head { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; flex-wrap: wrap; }
.stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }
.stat { display: flex; flex-direction: column; gap: 6px; padding: 16px 18px; }
.stat strong { font-size: 28px; font-weight: 750; letter-spacing: -0.02em; display: flex; align-items: baseline; gap: 8px; }
.stat small { font-size: 13px; font-weight: 650; }
.up { color: var(--iq-success); } .down { color: var(--iq-danger); }
.tone-success { color: var(--iq-success); } .tone-warn { color: var(--iq-warn); } .tone-danger { color: var(--iq-danger); }
.list-card { display: flex; flex-direction: column; gap: 12px; }
.rows { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; }
.row { display: grid; grid-template-columns: 48px 1fr auto 52px 36px; align-items: center; gap: 14px; padding: 12px 8px; border-radius: 12px; cursor: pointer; }
.row:hover { background: var(--iq-surface-2); }
.row + .row { border-top: 1px solid var(--iq-border); }
.row-main { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.row-title { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.row-score { font-size: 20px; text-align: right; }
.del { min-height: 32px; padding: 0 6px; opacity: .5; }
.del:hover { opacity: 1; }
.empty { display: flex; flex-direction: column; align-items: center; gap: 10px; padding: 32px 12px; text-align: center; }
.empty-icon { font-size: 40px; }
.center { display: grid; place-items: center; padding: 32px; }
@media (max-width: 860px) { .stats { grid-template-columns: repeat(2, 1fr); } }
@media (max-width: 560px) {
  .dash-head .iq-btn { width: 100%; }
  .row { grid-template-columns: 44px 1fr 44px; }
  .row > .iq-pill, .del { display: none; }
}
</style>
