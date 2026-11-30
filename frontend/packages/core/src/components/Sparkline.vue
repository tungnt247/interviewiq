<script setup lang="ts">
// Score trend (oldest → newest). Minimal on purpose: a line, the dots, the last value.
import { computed } from 'vue'

const props = withDefaults(defineProps<{ values: number[]; height?: number }>(), { height: 64 })
const W = 240
const pts = computed(() => {
  const v = props.values
  if (!v.length) return []
  const H = props.height - 12
  return v.map((y, i) => ({ x: v.length === 1 ? W / 2 : 6 + (i * (W - 12)) / (v.length - 1), y: 6 + H - (y / 100) * H, v: y }))
})
const path = computed(() => pts.value.map((p, i) => `${i ? 'L' : 'M'}${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(' '))
const area = computed(() => pts.value.length > 1 ? `${path.value} L${pts.value.at(-1)!.x} ${props.height} L${pts.value[0].x} ${props.height}Z` : '')
</script>

<template>
  <svg :viewBox="`0 0 ${W} ${height}`" class="spark" preserveAspectRatio="none" role="img" :aria-label="values.join(', ')">
    <path v-if="area" :d="area" fill="var(--iq-primary-50)" />
    <path :d="path" fill="none" stroke="var(--iq-primary)" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke" />
    <circle v-for="(p, i) in pts" :key="i" :cx="p.x" :cy="p.y" :r="i === pts.length - 1 ? 4 : 2.5" fill="var(--iq-primary)" />
  </svg>
</template>

<style scoped>
.spark { width: 100%; display: block; }
</style>
