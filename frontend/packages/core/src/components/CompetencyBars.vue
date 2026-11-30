<script setup lang="ts">
// Competency scores (1–5) with the level target marker from the learning plan.
import { useI18n } from 'vue-i18n'

defineProps<{ items: { key: string; name: string; score: number | null; target?: number | null }[] }>()
const { t } = useI18n()
const tone = (s: number, target?: number | null) => (target != null ? (s >= target ? 'ok' : s >= target - 1 ? 'mid' : 'low') : s >= 3.5 ? 'ok' : s >= 2.5 ? 'mid' : 'low')
</script>

<template>
  <ul class="bars">
    <li v-for="c in items" :key="c.key">
      <div class="bars-head">
        <span>{{ c.name }}</span>
        <strong v-if="c.score != null">{{ c.score.toFixed(1) }}<small>/5</small></strong>
        <span v-else class="iq-faint">{{ t('results.notAssessed') }}</span>
      </div>
      <div class="track">
        <div v-if="c.score != null" class="fill" :class="tone(c.score, c.target)" :style="{ width: `${(c.score / 5) * 100}%` }" />
        <div v-if="c.target" class="target" :style="{ left: `${(c.target / 5) * 100}%` }" :title="`${t('results.target')}: ${c.target}`" />
      </div>
    </li>
  </ul>
</template>

<style scoped>
.bars { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 14px; }
.bars-head { display: flex; justify-content: space-between; align-items: baseline; font-size: 14px; margin-bottom: 6px; gap: 8px; }
.bars-head strong { font-size: 15px; }
.bars-head small { color: var(--iq-faint); font-weight: 500; }
.track { position: relative; height: 10px; border-radius: 999px; background: var(--iq-surface-2); border: 1px solid var(--iq-border); }
.fill { height: 100%; border-radius: 999px; transition: width .6s ease; }
.fill.ok { background: var(--iq-success); }
.fill.mid { background: var(--iq-warn); }
.fill.low { background: var(--iq-danger); }
.target { position: absolute; top: -4px; width: 3px; height: 16px; margin-left: -1.5px; border-radius: 2px; background: var(--iq-text); }
</style>
