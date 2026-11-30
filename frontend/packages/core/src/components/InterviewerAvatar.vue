<script setup lang="ts">
// The AI interviewer's video tile. `svg` comes from useInterviewRoom().interviewerSvg
// (lip-synced) or renderAvatarSvg() for static previews.
defineProps<{ svg: string; name?: string; title?: string; speaking?: boolean }>()
</script>

<template>
  <figure class="iv-tile" :class="{ speaking }">
    <!-- svg is generated locally from enum-only specs (no user strings), safe for v-html -->
    <div class="iv-face" v-html="svg" />
    <figcaption v-if="name">
      <strong>{{ name }}</strong><span v-if="title"> · {{ title }}</span>
    </figcaption>
  </figure>
</template>

<style scoped>
.iv-tile { position: relative; margin: 0; aspect-ratio: 16 / 9; border-radius: 12px; overflow: hidden; background: #111; box-shadow: 0 0 0 2px transparent; transition: box-shadow .15s; }
.iv-tile.speaking { box-shadow: 0 0 0 3px #4f8cff; }
.iv-face, .iv-face :deep(svg) { width: 100%; height: 100%; display: block; }
figcaption { position: absolute; left: 10px; bottom: 10px; padding: 4px 10px; border-radius: 6px; background: rgb(0 0 0 / .55); color: #fff; font-size: 13px; }
</style>
