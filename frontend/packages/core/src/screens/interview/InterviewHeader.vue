<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Interviewer } from '@iq/core/api/client'
import type { InterviewerAppearance } from '@iq/core/avatar/spec'
import { fmtClock } from '@iq/core/ui/format'
import AvatarImg from '@iq/core/components/AvatarImg.vue'

const props = defineProps<{ persona: Interviewer | null; look: InterviewerAppearance | null; asked: number; total: number; startedAt: number | null; done: boolean; dark?: boolean }>()
const emit = defineEmits<{ end: [] }>()
const { t } = useI18n()
const now = ref(Date.now())
const timer = window.setInterval(() => { now.value = Date.now() }, 1000)
onBeforeUnmount(() => window.clearInterval(timer))
const elapsed = computed(() => (props.startedAt ? fmtClock(now.value - props.startedAt) : '00:00'))
const pct = computed(() => (props.total ? Math.min(100, (props.asked / props.total) * 100) : 0))
</script>

<template>
  <header class="ih" :class="{ dark }">
    <AvatarImg :look="look" id="ih" round :size="40" />
    <div class="ih-who">
      <strong>{{ persona?.name }}</strong>
      <span>{{ persona?.title }}</span>
    </div>
    <div class="ih-progress">
      <span>{{ t('interview.question', { n: Math.max(1, asked), total }) }} · ⏱ {{ elapsed }}</span>
      <div class="bar"><div :style="{ width: `${pct}%` }" /></div>
    </div>
    <button v-if="!done" class="iq-btn iq-btn--danger" @click="emit('end')">{{ t('interview.end') }}</button>
  </header>
</template>

<style scoped>
.ih { display: flex; align-items: center; gap: 12px; padding: calc(10px + var(--iq-safe-top)) 16px 10px; background: var(--iq-surface); border-bottom: 1px solid var(--iq-border); }
.ih.dark { background: #12151C; border-color: #262B36; color: #fff; }
.ih-who { display: flex; flex-direction: column; min-width: 0; }
.ih-who span { font-size: 12px; color: var(--iq-faint); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ih-progress { flex: 1; display: flex; flex-direction: column; gap: 6px; align-items: flex-end; font-size: 13px; color: var(--iq-muted); min-width: 0; }
.dark .ih-progress { color: #AEB6C7; }
.bar { width: min(260px, 100%); height: 6px; border-radius: 999px; background: var(--iq-surface-2); overflow: hidden; }
.dark .bar { background: #262B36; }
.bar div { height: 100%; background: var(--iq-primary); transition: width .4s ease; }
@media (max-width: 560px) { .ih-who span { display: none; } }
</style>
