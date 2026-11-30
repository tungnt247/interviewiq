<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import type { DeliveryResult } from '@iq/core/api/features'

defineProps<{ m: DeliveryResult }>()
const { t } = useI18n()
const pct = (x: number | null | undefined) => (x == null ? '–' : `${Math.round(x * 100)}%`)
</script>

<template>
  <section class="iq-card dc" data-test="delivery-card">
    <h2>🎥 {{ t('ai.delivery.title') }}</h2>
    <div class="metrics">
      <div v-if="m.eye_contact_pct != null"><span class="iq-faint">{{ t('ai.delivery.eye') }}</span><strong>{{ pct(m.eye_contact_pct) }}</strong></div>
      <div v-if="m.face_visible_pct != null"><span class="iq-faint">{{ t('ai.delivery.face') }}</span><strong>{{ pct(m.face_visible_pct) }}</strong></div>
      <div v-if="m.head_movement != null"><span class="iq-faint">{{ t('ai.delivery.head') }}</span><strong>{{ pct(m.head_movement) }}</strong></div>
      <div><span class="iq-faint">{{ t('ai.delivery.pauseRatio') }}</span><strong>{{ pct(m.pause_ratio) }}</strong></div>
      <div><span class="iq-faint">{{ t('ai.delivery.pauses') }}</span><strong>{{ m.long_pauses }}</strong></div>
      <div v-if="m.pitch_variability != null"><span class="iq-faint">{{ t('ai.delivery.pitch') }}</span><strong>{{ m.pitch_variability.toFixed(1) }} st</strong></div>
      <div><span class="iq-faint">{{ t('ai.delivery.speaking') }}</span><strong>{{ Math.round(m.speaking_time_s) }}s</strong></div>
    </div>
    <ul class="tips">
      <li v-for="tip in m.tips" :key="tip.code" :class="tip.level">{{ tip.level === 'good' ? '✓' : tip.level === 'warn' ? '⚠' : 'ℹ' }} {{ t(`ai.delivery.tips.${tip.code}`, { count: tip.count ?? 0 }) }}</li>
    </ul>
  </section>
</template>

<style scoped>
.dc { display: flex; flex-direction: column; gap: 14px; }
.metrics { display: grid; grid-template-columns: repeat(auto-fill, minmax(120px, 1fr)); gap: 10px; }
.metrics > div { display: flex; flex-direction: column; padding: 10px 12px; border-radius: 10px; background: var(--iq-surface-2); }
.metrics strong { font-size: 20px; }
.tips { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
.tips li { padding: 8px 12px; border-radius: 8px; background: var(--iq-surface-2); }
.tips .good { background: var(--iq-success-50); } .tips .warn { background: var(--iq-warn-50); }
</style>
