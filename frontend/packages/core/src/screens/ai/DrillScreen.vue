<script setup lang="ts">
// Today's drill: one item at a time; reviews (spaced repetition) first, then new questions.
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ai, localDay, type Drill } from '@iq/core/api/features'
import { useNav } from '@iq/core/nav'
import { platform } from '@iq/core/platform'
import MicButton from '@iq/core/components/MicButton.vue'

const { t } = useI18n()
const nav = useNav()
const drill = ref<Drill | null>(null)
const idx = ref(0)
const answer = ref('')
const busy = ref(false)
const error = ref('')

onMounted(async () => {
  try {
    drill.value = await ai.drillToday(localDay())
    const firstOpen = drill.value.items.findIndex((i) => i.score == null)
    idx.value = firstOpen < 0 ? drill.value.items.length - 1 : firstOpen
  } catch (e: any) { error.value = e?.message ?? t('common.error') }
})
const item = computed(() => drill.value?.items[idx.value])
const answered = computed(() => drill.value?.items.filter((i) => i.score != null).length ?? 0)

async function submit() {
  if (!drill.value || !answer.value.trim()) return
  busy.value = true; error.value = ''
  try {
    drill.value = await ai.drillAnswer(drill.value.id, idx.value, answer.value.trim())
    platform().haptic(drill.value.items[idx.value].score! >= 4 ? 'success' : 'light')
  } catch (e: any) { error.value = e?.message ?? t('common.error') } finally { busy.value = false }
}
function next() { answer.value = ''; idx.value = Math.min(idx.value + 1, (drill.value?.items.length ?? 1) - 1) }
</script>

<template>
  <div class="iq iq-screen narrow">
    <div class="iq-row between">
      <h1 class="iq-app-hide">{{ t('ai.drill.title') }}</h1>
      <span v-if="drill" class="iq-pill">{{ t('ai.drill.progress', { done: answered, total: drill.items.length }) }}</span>
    </div>
    <p v-if="error" class="iq-error">{{ error }}</p>
    <div v-if="!drill && !error" class="iq-card"><span class="iq-spinner" /></div>
    <template v-else-if="drill">
      <div class="dots"><span v-for="(it, i) in drill.items" :key="i" :class="{ on: i === idx, ok: (it.score ?? 0) >= 4, bad: it.score != null && it.score < 4 }" @click="idx = i; answer = ''" /></div>

      <section v-if="drill.status === 'done' && answered === drill.items.length && item?.score != null && idx === drill.items.length - 1" class="iq-card done">
        <h2>🎉 {{ t('ai.drill.done') }}</h2>
        <button class="iq-btn" @click="nav.tool('hub')">{{ t('ai.drill.back') }}</button>
      </section>

      <section v-if="item" class="iq-card q" data-test="drill-item">
        <div class="iq-row">
          <span class="iq-pill" :class="item.kind === 'review' ? 'iq-pill--warn' : 'iq-pill--primary'">{{ t(`ai.drill.${item.kind}`) }}</span>
          <span class="iq-faint">{{ item.question.competency }} · {{ t('prep.difficulty') }} {{ item.question.difficulty }}/5</span>
        </div>
        <h2>{{ item.question.text }}</h2>
        <template v-if="item.score == null">
          <textarea v-model="answer" class="iq-textarea" rows="6" :placeholder="t('ai.drill.answer')" />
          <div class="iq-row between">
            <MicButton v-model="answer" :lang="drill.language" />
            <button class="iq-btn iq-btn--primary" :disabled="busy || !answer.trim()" data-test="drill-submit" @click="submit">
              <span v-if="busy" class="iq-spinner" />{{ t('ai.drill.submit') }}
            </button>
          </div>
        </template>
        <template v-else>
          <blockquote class="mine">{{ item.answer }}</blockquote>
          <div class="fb">
            <strong class="sc" :class="item.score >= 4 ? 'ok' : item.score >= 3 ? 'mid' : 'bad'">{{ t('ai.drill.score', { n: item.score }) }}</strong>
            <p>{{ item.feedback?.evidence }}</p>
            <ul v-if="item.feedback?.improvements?.length"><li v-for="x in item.feedback.improvements" :key="x">{{ x }}</li></ul>
            <details v-if="item.feedback?.better_answer"><summary>{{ t('results.betterAnswer') }}</summary><p>{{ item.feedback.better_answer }}</p></details>
          </div>
          <button v-if="idx < drill.items.length - 1" class="iq-btn iq-btn--primary next" data-test="drill-next" @click="next">{{ t('ai.drill.next') }} →</button>
        </template>
      </section>
    </template>
  </div>
</template>

<style scoped>
.narrow { max-width: 820px; }
.between { justify-content: space-between; }
.dots { display: flex; gap: 6px; }
.dots span { flex: 1; height: 6px; border-radius: 99px; background: var(--iq-border); cursor: pointer; }
.dots span.ok { background: var(--iq-success); } .dots span.bad { background: var(--iq-warn); }
.dots span.on { outline: 2px solid var(--iq-primary); outline-offset: 1px; }
.q { display: flex; flex-direction: column; gap: 14px; }
.mine { margin: 0; padding: 12px 14px; border-left: 3px solid var(--iq-primary); background: var(--iq-surface-2); border-radius: 8px; white-space: pre-wrap; }
.fb { display: flex; flex-direction: column; gap: 8px; }
.fb ul { margin: 0; padding-left: 20px; }
.sc { font-size: 18px; } .sc.ok { color: var(--iq-success); } .sc.mid { color: var(--iq-warn); } .sc.bad { color: var(--iq-danger); }
.next { align-self: flex-end; }
.done { text-align: center; display: flex; flex-direction: column; gap: 12px; align-items: center; }
</style>
