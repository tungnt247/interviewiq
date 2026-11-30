<script setup lang="ts">
// Minimal whiteboard (pointer events → works with mouse, pen and touch). Exports a PNG.
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
const canvas = ref<HTMLCanvasElement | null>(null)
const color = ref('#1A1F2C')
const dirty = ref(false)
let ctx: CanvasRenderingContext2D | null = null
let drawing = false

onMounted(() => {
  const c = canvas.value!
  const ratio = Math.min(2, window.devicePixelRatio || 1)
  c.width = c.clientWidth * ratio; c.height = c.clientHeight * ratio
  ctx = c.getContext('2d')!
  ctx.scale(ratio, ratio)
  clear()
})
function pos(e: PointerEvent) { const r = canvas.value!.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top] as const }
function down(e: PointerEvent) {
  drawing = true; canvas.value!.setPointerCapture(e.pointerId)
  const [x, y] = pos(e); ctx!.beginPath(); ctx!.moveTo(x, y)
  ctx!.strokeStyle = color.value; ctx!.lineWidth = color.value === '#FFFFFF' ? 18 : 2.5; ctx!.lineCap = 'round'; ctx!.lineJoin = 'round'
}
function move(e: PointerEvent) { if (!drawing) return; const [x, y] = pos(e); ctx!.lineTo(x, y); ctx!.stroke(); dirty.value = true }
function up() { drawing = false }
function clear() { if (!ctx || !canvas.value) return; ctx.fillStyle = '#FFFFFF'; ctx.fillRect(0, 0, canvas.value.width, canvas.value.height); dirty.value = false }
/** PNG (base64, no data: prefix) or null when nothing was drawn. */
function snapshot(): string | null { return dirty.value ? canvas.value!.toDataURL('image/png').split(',')[1] : null }
defineExpose({ snapshot, dirty })
</script>

<template>
  <div class="wb">
    <div class="iq-row tools">
      <button v-for="c in ['#1A1F2C', '#3D5AFE', '#E03131', '#2B9348', '#FFFFFF']" :key="c" class="sw" :style="{ background: c }" :aria-pressed="color === c" :title="c === '#FFFFFF' ? 'eraser' : c" @click="color = c" />
      <button class="iq-btn sm" @click="clear">{{ t('ai.code.clear') }}</button>
    </div>
    <canvas ref="canvas" @pointerdown="down" @pointermove="move" @pointerup="up" @pointercancel="up" @pointerleave="up" />
  </div>
</template>

<style scoped>
.wb { display: flex; flex-direction: column; gap: 8px; height: 100%; }
canvas { flex: 1; width: 100%; min-height: 280px; border: 1px solid var(--iq-border); border-radius: 10px; touch-action: none; background: #fff; cursor: crosshair; }
.sw { width: 26px; height: 26px; border-radius: 50%; border: 2px solid var(--iq-border); cursor: pointer; }
.sw[aria-pressed="true"] { outline: 3px solid var(--iq-primary-50); border-color: var(--iq-primary); }
.sm { min-height: 32px; padding: 0 12px; font-size: 13px; margin-left: auto; }
</style>
