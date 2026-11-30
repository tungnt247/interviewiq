<script setup lang="ts">
// Mentor review: AI-flagged moments + the transcript (visible because the learner asked),
// mentor comments per highlight, claim / complete. Learners see the same page read-only.
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ai, type MentorReview } from '@iq/core/api/features'
import { useSessionStore } from '@iq/core/stores/session'
import { fmtDateTime } from '@iq/core/ui/format'

const props = defineProps<{ id: string }>()
const { t, locale } = useI18n()
const session = useSessionStore()
const r = ref<MentorReview | null>(null)
const error = ref('')
const drafts = ref<Record<number, string>>({})
const summary = ref('')
const busy = ref(false)

onMounted(async () => { try { r.value = await ai.review(props.id) } catch (e: any) { error.value = e?.message ?? t('common.error') } })
const isLearner = computed(() => r.value?.learner_id === session.userId)
const turnsFor = (seqs: number[]) => (r.value?.turns ?? []).filter((x) => seqs.includes(x.seq))
async function act(fn: () => Promise<MentorReview>) {
  busy.value = true; error.value = ''
  try { const out = await fn(); r.value = { ...out, turns: r.value?.turns } } catch (e: any) { error.value = e?.message ?? t('common.error') } finally { busy.value = false }
}
const comment = (i?: number) => act(async () => { const key = i ?? -1; const out = await ai.commentReview(props.id, drafts.value[key], i); drafts.value[key] = ''; return out })
</script>

<template>
  <div class="iq iq-screen">
    <h1 class="iq-app-hide">{{ t('ai.mentor.title') }}</h1>
    <p v-if="error" class="iq-error">{{ error }}</p>
    <div v-if="!r && !error" class="iq-card"><span class="iq-spinner" /></div>
    <template v-else-if="r">
      <section class="iq-card iq-row between">
        <div><span class="iq-pill" :class="{ 'iq-pill--warn': r.status === 'open', 'iq-pill--primary': r.status === 'in_review', 'iq-pill--success': r.status === 'done' }">{{ t(`ai.mentor.status.${r.status}`) }}</span>
          <p v-if="r.note" class="note">“{{ r.note }}”</p></div>
        <button v-if="!isLearner && r.status === 'open'" class="iq-btn iq-btn--primary" :disabled="busy" data-test="review-claim" @click="act(() => ai.claimReview(id))">{{ t('ai.mentor.claim') }}</button>
      </section>
      <h2>⚑ {{ t('ai.mentor.highlights') }}</h2>
      <article v-for="(h, i) in r.highlights" :key="h.question_id" class="iq-card hl" data-test="review-highlight">
        <div class="iq-row between"><strong>{{ h.question }}</strong><span class="iq-pill iq-pill--warn">{{ t('ai.mentor.aiScore', { n: h.ai_score }) }}</span></div>
        <span class="iq-faint">{{ h.competency }}</span>
        <div v-if="r.turns" class="turns">
          <p v-for="x in turnsFor(h.turn_seqs)" :key="x.seq" :class="x.role"><b>{{ x.role === 'candidate' ? '🙋' : '🎙' }}</b> {{ x.content }}</p>
        </div>
        <p class="iq-muted">AI: {{ h.ai_evidence }}</p>
        <ul v-if="h.ai_improvements.length"><li v-for="x in h.ai_improvements" :key="x">{{ x }}</li></ul>
        <div class="comments">
          <p v-for="(c, j) in r.comments.filter((c) => c.highlight_index === i)" :key="j" class="c"><b>{{ c.author }}</b> <span class="iq-faint">{{ fmtDateTime(c.at, locale) }}</span><br />{{ c.text }}</p>
        </div>
        <form v-if="!isLearner && r.status !== 'done'" class="iq-row" @submit.prevent="comment(i)">
          <input v-model="drafts[i]" class="iq-input grow" :placeholder="t('ai.mentor.comment')" :data-test="`comment-${i}`" />
          <button class="iq-btn" :disabled="busy || !drafts[i]?.trim()">{{ t('ai.mentor.comment') }}</button>
        </form>
      </article>
      <section class="iq-card">
        <h3>{{ t('ai.mentor.comments') }}</h3>
        <p v-for="(c, j) in r.comments.filter((c) => c.highlight_index == null)" :key="j" class="c" :class="{ sum: c.summary }"><b>{{ c.author }}</b> <span class="iq-faint">{{ fmtDateTime(c.at, locale) }}</span><br />{{ c.text }}</p>
        <form v-if="!isLearner && r.status !== 'done'" class="iq-stack" @submit.prevent="act(() => ai.completeReview(id, summary || undefined))">
          <textarea v-model="summary" class="iq-textarea" rows="3" :placeholder="t('ai.mentor.summary')" />
          <button class="iq-btn iq-btn--primary" :disabled="busy" data-test="review-complete">{{ t('ai.mentor.complete') }}</button>
        </form>
      </section>
    </template>
  </div>
</template>

<style scoped>
.between { justify-content: space-between; }
.note { margin-top: 8px; color: var(--iq-muted); font-style: italic; }
.hl { display: flex; flex-direction: column; gap: 8px; }
.hl ul { margin: 0; padding-left: 20px; }
.turns { display: flex; flex-direction: column; gap: 6px; padding: 10px; border-radius: 10px; background: var(--iq-surface-2); }
.turns p.candidate { color: var(--iq-text); } .turns p.interviewer { color: var(--iq-muted); }
.comments { display: flex; flex-direction: column; gap: 6px; }
.c { padding: 8px 12px; border-left: 3px solid var(--iq-primary); background: var(--iq-primary-50); border-radius: 6px; }
.c.sum { border-color: var(--iq-success); background: var(--iq-success-50); }
.grow { flex: 1; }
</style>
