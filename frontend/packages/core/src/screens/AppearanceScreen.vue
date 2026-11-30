<script setup lang="ts">
// Default looks: "Apply" here saves the current look as the user's default preset,
// which new interviews pick up automatically (see backend resolution order).
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import AppearanceEditor from '@iq/core/components/AppearanceEditor.vue'
import { useAppearanceStore } from '@iq/core/stores/appearance'
import type { CandidateAppearance, InterviewerAppearance } from '@iq/core/avatar/spec'

const { t, locale } = useI18n()
const store = useAppearanceStore()
const lang = computed(() => (locale.value === 'vi' ? 'vi' : 'en') as 'vi' | 'en')
const saved = ref('')

async function onApply(p: { interviewer?: InterviewerAppearance; candidate?: CandidateAppearance }) {
  const target = p.interviewer ? 'interviewer' : 'candidate'
  await store.savePreset(target, lang.value === 'vi' ? 'Mặc định' : 'Default', { isDefault: true })
  saved.value = lang.value === 'vi' ? '✓ Đã lưu làm mặc định cho các buổi phỏng vấn mới' : '✓ Saved as default for new interviews'
}
</script>

<template>
  <div class="iq iq-screen">
    <div>
      <h1 class="iq-app-hide">{{ t('appearance.title') }}</h1>
      <p class="iq-muted">{{ t('appearance.subtitle') }}</p>
    </div>
    <section class="iq-card">
      <AppearanceEditor :lang="lang" @apply="onApply" />
      <p v-if="saved" class="ok">{{ saved }}</p>
    </section>
  </div>
</template>

<style scoped>
.ok { margin-top: 12px; color: var(--iq-success); font-weight: 600; }
</style>
