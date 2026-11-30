<script setup lang="ts">
// Static avatar image (picker cards, history rows). Rendered once per input change.
import { computed } from 'vue'
import { renderAvatarSvg } from '@iq/core/avatar/render'
import type { InterviewerAppearance } from '@iq/core/avatar/spec'

const props = withDefaults(defineProps<{ look: InterviewerAppearance | null | undefined; id: string; round?: boolean; size?: number }>(), { round: false, size: 0 })
const svg = computed(() => props.look
  ? renderAvatarSvg(props.look.avatar, { background: props.look.background, demeanor: props.look.demeanor, idPrefix: `ai-${props.id}` })
  : '')
</script>

<template>
  <!-- enum-only input → generated SVG; no user strings, safe for v-html -->
  <div class="iq-avatar" :class="{ round }" :style="size ? { width: `${size}px`, height: `${size}px` } : undefined" v-html="svg" />
</template>

<style scoped>
.iq-avatar { aspect-ratio: 16 / 9; overflow: hidden; border-radius: 12px; background: var(--iq-surface-2); }
.iq-avatar :deep(svg) { width: 100%; height: 100%; display: block; }
/* Round: crop the 16:9 tile around the face. */
.iq-avatar.round { aspect-ratio: 1; border-radius: 50%; }
.iq-avatar.round :deep(svg) { width: 300%; height: 300%; transform: translate(-33.3%, -22%); }
</style>
