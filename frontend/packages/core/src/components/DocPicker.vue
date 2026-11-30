<script setup lang="ts">
// Pick one of the user's parsed CVs / JDs (uploaded via the prep wizard).
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { DocumentOut } from '@iq/core/api/client'
import { ai } from '@iq/core/api/features'
import { fmtDate } from '@iq/core/ui/format'

const props = defineProps<{ kind: 'cv' | 'jd'; label: string; optional?: boolean; preselect?: boolean }>()
const model = defineModel<string | null>({ default: null })
const { t, locale } = useI18n()
const docs = ref<DocumentOut[]>([])
const loaded = ref(false)
onMounted(async () => {
  try {
    docs.value = (await ai.documents(props.kind)).filter((d) => d.status === 'parsed')
    if ((!props.optional || props.preselect) && !model.value && docs.value.length) model.value = docs.value[0].id
  } finally { loaded.value = true }
})
defineExpose({ docs })
</script>

<template>
  <label class="iq-label">
    {{ label }}
    <select class="iq-select" :value="model ?? ''" :disabled="!docs.length" @change="model = ($event.target as HTMLSelectElement).value || null">
      <option v-if="optional || !docs.length" value="">{{ optional ? '—' : loaded ? t('ai.cv.noCv') : t('common.loading') }}</option>
      <option v-for="d in docs" :key="d.id" :value="d.id">{{ d.profile?.title || d.profile?.name || d.filename }} · {{ fmtDate(d.created_at, locale) }}</option>
    </select>
  </label>
</template>
