<script setup lang="ts">
// Toggle dictation into a v-model'd text. Falls back to typing where STT is unavailable.
import { watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useSpeech } from '@iq/core/composables/useSpeech'

const props = defineProps<{ lang: string; startLabel?: string; stopLabel?: string }>()
const model = defineModel<string>({ default: '' })
const emit = defineEmits<{ stopped: [{ text: string; latencyMs: number | null; durationMs: number | null }] }>()
const { t } = useI18n()
const sp = useSpeech()
watch(sp.text, (v) => { if (sp.listening.value) model.value = v })

async function toggle() {
  if (sp.listening.value) {
    const text = await sp.stop()
    model.value = text
    emit('stopped', { text, latencyMs: sp.latencyMs.value, durationMs: sp.durationMs.value })
  } else await sp.start(props.lang)
}
defineExpose({ cue: sp.cue, latencyMs: sp.latencyMs, durationMs: sp.durationMs })
</script>

<template>
  <span class="mic">
    <button type="button" class="iq-btn" :class="{ rec: sp.listening.value }" :disabled="sp.supported.value === false" @click="toggle">
      {{ sp.listening.value ? (stopLabel ?? t('ai.mic.stop')) : (startLabel ?? t('ai.mic.start')) }}
    </button>
    <span v-if="sp.supported.value === false" class="iq-faint">{{ t('ai.mic.unsupported') }}</span>
    <span v-else-if="sp.listening.value" class="iq-faint live">● {{ t('ai.mic.listening') }}</span>
    <span v-if="sp.error.value" class="iq-error">{{ sp.error.value }}</span>
  </span>
</template>

<style scoped>
.mic { display: inline-flex; gap: 10px; align-items: center; flex-wrap: wrap; }
.rec { background: var(--iq-danger); border-color: var(--iq-danger); color: #fff; }
.live { color: var(--iq-danger); animation: pulse 1.2s infinite; }
@keyframes pulse { 50% { opacity: .4; } }
</style>
