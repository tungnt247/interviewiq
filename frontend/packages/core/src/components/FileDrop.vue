<script setup lang="ts">
// Upload box with drag & drop (web) and tap-to-pick (mobile WebView shows the native picker).
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { DocumentOut } from '@iq/core/api/client'

defineProps<{ title: string; doc: DocumentOut | null; busy: boolean; error?: string }>()
const emit = defineEmits<{ file: [File]; clear: [] }>()
const { t } = useI18n()
const over = ref(false)
const input = ref<HTMLInputElement | null>(null)
const accept = '.pdf,.docx,.txt,.md,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain'

function onDrop(e: DragEvent) {
  over.value = false
  const f = e.dataTransfer?.files?.[0]
  if (f) emit('file', f)
}
function onPick(e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0]
  if (f) emit('file', f)
  ;(e.target as HTMLInputElement).value = ''
}
</script>

<template>
  <div class="drop" :class="{ over, filled: !!doc }" role="button" tabindex="0"
       @click="!busy && input?.click()" @keydown.enter="input?.click()"
       @dragover.prevent="over = true" @dragleave="over = false" @drop.prevent="onDrop">
    <input ref="input" type="file" :accept="accept" hidden @change="onPick">
    <div class="drop-head">
      <h3>{{ title }}</h3>
      <span v-if="busy" class="iq-pill iq-pill--primary"><span class="iq-spinner mini" /> {{ t('prep.parsing') }}</span>
      <span v-else-if="doc?.status === 'parsed'" class="iq-pill iq-pill--success">✓ {{ t('prep.parsed') }}</span>
    </div>
    <template v-if="doc && !busy">
      <p class="file">📄 {{ doc.filename }}</p>
      <div v-if="doc.profile" class="chips">
        <span v-if="doc.profile.title" class="iq-pill">{{ doc.profile.title }}</span>
        <span v-if="doc.profile.seniority" class="iq-pill iq-pill--primary">{{ doc.profile.seniority }}</span>
        <span v-for="s in (doc.profile.required_skills ?? doc.profile.skills?.map((x: any) => x.name) ?? []).slice(0, 8)" :key="s" class="iq-pill">{{ s }}</span>
      </div>
      <button class="iq-btn iq-btn--ghost clear" @click.stop="emit('clear')">✕</button>
    </template>
    <template v-else-if="!busy">
      <div class="drop-icon">⬆</div>
      <p class="iq-muted">{{ t('prep.drop') }}</p>
      <p class="iq-faint">{{ t('prep.formats') }}</p>
    </template>
    <p v-if="error" class="iq-error">{{ error }}</p>
  </div>
</template>

<style scoped>
.drop { position: relative; display: flex; flex-direction: column; gap: 10px; min-height: 180px; padding: 18px; border: 2px dashed var(--iq-border); border-radius: var(--iq-radius);
  background: var(--iq-surface); cursor: pointer; transition: border-color .15s, background .15s; }
.drop:hover, .drop.over { border-color: var(--iq-primary); background: var(--iq-primary-50); }
.drop.filled { border-style: solid; }
.drop-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.drop-icon { width: 44px; height: 44px; border-radius: 12px; display: grid; place-items: center; background: var(--iq-primary-50); color: var(--iq-primary); font-size: 20px; margin-top: 8px; }
.file { font-weight: 600; word-break: break-all; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.clear { position: absolute; right: 6px; bottom: 6px; min-height: 32px; padding: 0 10px; }
.iq-spinner.mini { width: 12px; height: 12px; border-width: 2px; }
</style>
