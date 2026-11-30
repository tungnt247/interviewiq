<script setup lang="ts">
import { computed } from 'vue'
import { scoreTone } from '@iq/core/ui/format'

const props = withDefaults(defineProps<{ score: number | null; size?: number; label?: string }>(), { size: 120 })
const r = 52
const c = 2 * Math.PI * r
const dash = computed(() => (props.score == null ? 0 : (Math.max(0, Math.min(100, props.score)) / 100) * c))
const color = computed(() => ({ success: 'var(--iq-success)', warn: 'var(--iq-warn)', danger: 'var(--iq-danger)', muted: 'var(--iq-faint)' })[scoreTone(props.score)])
</script>

<template>
  <div class="ring" :style="{ width: `${size}px`, height: `${size}px` }" role="img" :aria-label="`${label ?? ''} ${score ?? '–'}/100`">
    <svg viewBox="0 0 120 120">
      <circle cx="60" cy="60" :r="r" fill="none" stroke="var(--iq-surface-2)" stroke-width="10" />
      <circle cx="60" cy="60" :r="r" fill="none" :stroke="color" stroke-width="10" stroke-linecap="round"
              :stroke-dasharray="`${dash} ${c}`" transform="rotate(-90 60 60)" style="transition: stroke-dasharray .6s ease" />
    </svg>
    <div class="ring-text">
      <strong :style="{ fontSize: `${size * 0.27}px` }">{{ score ?? '–' }}</strong>
      <span v-if="label">{{ label }}</span>
    </div>
  </div>
</template>

<style scoped>
.ring { position: relative; flex: none; }
.ring svg { width: 100%; height: 100%; }
.ring-text { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; line-height: 1.05; }
.ring-text strong { font-weight: 750; letter-spacing: -0.02em; }
.ring-text span { font-size: 12px; color: var(--iq-muted); margin-top: 2px; }
</style>
