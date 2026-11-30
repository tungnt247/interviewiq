<script setup lang="ts">
// STAR story bank: auto-extracted from interviews + manual; completeness per story;
// "which story fits this question?" matching.
import { onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ai, type Story, type StoryMatch } from '@iq/core/api/features'

const { t } = useI18n()
const stories = ref<Story[]>([])
const loading = ref(true)
const error = ref('')
const editing = ref<string | 'new' | null>(null)
const form = reactive({ title: '', situation: '', task: '', action: '', result: '', competencies: '' })
const question = ref('')
const matches = ref<StoryMatch[] | null>(null)
const matching = ref(false)
const PARTS = ['situation', 'task', 'action', 'result'] as const

onMounted(load)
async function load() {
  try { stories.value = await ai.stories() } catch (e: any) { error.value = e?.message ?? t('common.error') } finally { loading.value = false }
}
function edit(s: Story | null) {
  editing.value = s?.id ?? 'new'
  Object.assign(form, s ? { ...s, competencies: s.competencies.join(', ') } : { title: '', situation: '', task: '', action: '', result: '', competencies: '' })
}
async function save() {
  const body = { ...form, competencies: form.competencies.split(',').map((x) => x.trim()).filter(Boolean) }
  try {
    if (editing.value === 'new') stories.value = [await ai.createStory(body), ...stories.value]
    else {
      const s = await ai.updateStory(editing.value!, body)
      stories.value = stories.value.map((x) => (x.id === s.id ? s : x))
    }
    editing.value = null
  } catch (e: any) { error.value = e?.message ?? t('common.error') }
}
async function remove(id: string) {
  if (!confirm(t('common.delete') + '?')) return
  await ai.deleteStory(id)
  stories.value = stories.value.filter((x) => x.id !== id)
}
async function suggest() {
  matching.value = true; matches.value = null
  try { matches.value = await ai.suggestStories(question.value.trim()) } catch (e: any) { error.value = e?.message ?? t('common.error') } finally { matching.value = false }
}
const missingLabel = (s: Story) => s.missing.map((m) => t(`ai.stories.fields.${m}`)).join(', ')
</script>

<template>
  <div class="iq iq-screen">
    <header class="iq-row between">
      <div class="iq-app-hide"><h1>{{ t('ai.stories.title') }}</h1><p class="iq-muted">{{ t('ai.stories.subtitle') }}</p></div>
      <button class="iq-btn iq-btn--primary" data-test="story-add" @click="edit(null)">＋ {{ t('ai.stories.add') }}</button>
    </header>
    <p v-if="error" class="iq-error">{{ error }}</p>

    <section class="iq-card suggest">
      <h3>🎯 {{ t('ai.stories.suggest') }}</h3>
      <form class="iq-row" @submit.prevent="suggest">
        <input v-model="question" class="iq-input grow" :placeholder="t('ai.stories.suggestPh')" />
        <button class="iq-btn iq-btn--primary" :disabled="matching || question.trim().length < 3 || !stories.length">{{ t('ai.stories.suggestBtn') }}</button>
      </form>
      <span v-if="matching" class="iq-spinner" />
      <ul v-if="matches" class="matches">
        <li v-for="m in matches" :key="m.story_id">
          <div class="iq-row between"><strong>{{ m.story.title }}</strong><span class="iq-pill iq-pill--success">{{ t('ai.stories.fit', { n: m.fit }) }}</span></div>
          <p class="iq-muted">{{ m.reason }}</p>
          <p v-if="m.angle"><b>{{ t('ai.stories.angle') }}:</b> {{ m.angle }}</p>
        </li>
      </ul>
    </section>

    <section v-if="editing" class="iq-card editor">
      <label class="iq-label">{{ t('ai.stories.fields.title') }}<input v-model="form.title" class="iq-input" data-test="story-title" /></label>
      <div class="star">
        <label v-for="p in PARTS" :key="p" class="iq-label">{{ t(`ai.stories.fields.${p}`) }}<textarea v-model="form[p]" class="iq-textarea" rows="3" /></label>
      </div>
      <label class="iq-label">{{ t('ai.stories.fields.competencies') }}<input v-model="form.competencies" class="iq-input" /></label>
      <div class="iq-row end">
        <button class="iq-btn" @click="editing = null">{{ t('common.cancel') }}</button>
        <button class="iq-btn iq-btn--primary" :disabled="!form.title.trim()" data-test="story-save" @click="save">{{ t('common.save') }}</button>
      </div>
    </section>

    <div v-if="loading" class="iq-card"><span class="iq-spinner" /></div>
    <p v-else-if="!stories.length" class="iq-card iq-muted">{{ t('ai.stories.empty') }}</p>
    <div class="list">
      <article v-for="s in stories" :key="s.id" class="iq-card story">
        <div class="iq-row between">
          <h3>{{ s.title }}</h3>
          <span class="iq-pill" :class="s.missing.length ? 'iq-pill--warn' : 'iq-pill--success'">{{ s.missing.length ? t('ai.stories.missing', { parts: missingLabel(s) }) : t('ai.stories.complete') }}</span>
        </div>
        <div class="meter"><span :style="{ width: s.completeness * 100 + '%' }" /></div>
        <dl>
          <template v-for="p in PARTS" :key="p"><dt>{{ p[0].toUpperCase() }}</dt><dd :class="{ empty: !s[p] }">{{ s[p] || '—' }}</dd></template>
        </dl>
        <div class="iq-row between">
          <div class="iq-row tags"><span v-for="c in s.competencies" :key="c" class="iq-pill">{{ c }}</span><span v-if="s.source_interview_id" class="iq-faint">· {{ t('ai.stories.fromInterview') }}</span></div>
          <div class="iq-row"><button class="iq-btn iq-btn--ghost" @click="edit(s)">✎</button><button class="iq-btn iq-btn--ghost" @click="remove(s.id)">🗑</button></div>
        </div>
      </article>
    </div>
  </div>
</template>

<style scoped>
.between { justify-content: space-between; }
.end { justify-content: flex-end; }
.grow { flex: 1; min-width: 220px; }
.suggest, .editor { display: flex; flex-direction: column; gap: 12px; }
.matches { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 10px; }
.matches li { padding: 12px; border: 1px solid var(--iq-border); border-radius: 10px; display: flex; flex-direction: column; gap: 4px; }
.star { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.list { display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 16px; }
.story { display: flex; flex-direction: column; gap: 10px; }
.meter { height: 4px; border-radius: 99px; background: var(--iq-surface-2); overflow: hidden; }
.meter span { display: block; height: 100%; background: var(--iq-success); }
dl { display: grid; grid-template-columns: 22px 1fr; gap: 6px 8px; margin: 0; font-size: 14px; }
dt { font-weight: 800; color: var(--iq-primary); }
dd { margin: 0; line-height: 1.5; }
dd.empty { color: var(--iq-faint); }
.tags { gap: 6px; }
@media (max-width: 640px) { .star { grid-template-columns: 1fr; } .list { grid-template-columns: 1fr; } }
</style>
