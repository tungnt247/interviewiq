<script setup lang="ts">
// Self-introduction coach: tailored script → rehearse (STT) → coverage of key points,
// pace, fillers, length vs target, coaching tips.
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, type Lang } from '@iq/core/api/client'
import { ai, type IntroAttempt, type SelfIntro } from '@iq/core/api/features'
import { speak } from '@iq/core/platform'
import { bcp47 } from '@iq/core/composables/useSpeech'
import DocPicker from '@iq/core/components/DocPicker.vue'
import MicButton from '@iq/core/components/MicButton.vue'

const { t } = useI18n()
const languages = ref<{ code: Lang; native_name: string }[]>([])
const intros = ref<SelfIntro[]>([])
const intro = ref<SelfIntro | null>(null)
const form = ref({ cv_id: null as string | null, jd_id: null as string | null, language: 'ja' as Lang, duration_s: 60, formality: 'formal' as 'casual' | 'polite' | 'formal' })
const busy = ref(false)
const error = ref('')
const hide = ref(false)
const transcript = ref('')
const duration = ref<number | null>(null)
const result = ref<IntroAttempt | null>(null)

onMounted(async () => {
  try { [languages.value, intros.value] = await Promise.all([api.meta.languages(), ai.intros()]); intro.value = intros.value[0] ?? null } catch (e: any) { error.value = e?.message ?? '' }
})
async function create() {
  busy.value = true; error.value = ''
  try {
    const f = form.value
    intro.value = await ai.createIntro({ ...f, cv_id: f.cv_id ?? undefined, jd_id: f.jd_id ?? undefined })
    intros.value = [intro.value, ...intros.value]; result.value = null
  } catch (e: any) { error.value = e?.message ?? t('common.error') } finally { busy.value = false }
}
async function submit() {
  if (!intro.value || !transcript.value.trim()) return
  busy.value = true; error.value = ''
  try {
    result.value = await ai.introAttempt(intro.value.id, transcript.value.trim(), duration.value && duration.value >= 1000 ? duration.value : undefined)
    intro.value.attempts.push(result.value)
  } catch (e: any) { error.value = e?.message ?? t('common.error') } finally { busy.value = false }
}
</script>

<template>
  <div class="iq iq-screen">
    <header class="iq-app-hide"><h1>{{ t('ai.intro.title') }}</h1><p class="iq-muted">{{ t('ai.intro.subtitle') }}</p></header>
    <section class="iq-card form">
      <div class="grid">
        <DocPicker v-model="form.cv_id" kind="cv" :label="t('prep.cv')" optional preselect />
        <DocPicker v-model="form.jd_id" kind="jd" :label="t('prep.jd')" optional preselect />
        <label class="iq-label">{{ t('ai.intro.language') }}<select v-model="form.language" class="iq-select"><option v-for="l in languages" :key="l.code" :value="l.code">{{ l.native_name }}</option></select></label>
        <label class="iq-label">{{ t('ai.intro.duration') }}<select v-model.number="form.duration_s" class="iq-select"><option v-for="d in [30, 60, 90, 120]" :key="d" :value="d">{{ d }}s</option></select></label>
        <label class="iq-label">{{ t('ai.intro.formality') }}<select v-model="form.formality" class="iq-select"><option v-for="f in ['casual', 'polite', 'formal']" :key="f" :value="f">{{ t(`ai.intro.formalities.${f}`) }}</option></select></label>
      </div>
      <button class="iq-btn iq-btn--primary" :disabled="busy" data-test="intro-create" @click="create"><span v-if="busy" class="iq-spinner" />{{ busy ? t('ai.intro.creating') : t('ai.intro.create') }}</button>
      <p v-if="error" class="iq-error">{{ error }}</p>
    </section>

    <div v-if="intro" class="cols">
      <section class="iq-card script" data-test="intro-script">
        <div class="iq-row between"><h2>{{ t('ai.intro.script') }} · {{ intro.duration_s }}s</h2><button class="iq-btn" @click="speak(intro.script.text, bcp47(intro.language), 0.95)">{{ t('ai.intro.listen') }}</button></div>
        <p v-if="!hide" class="text" :lang="intro.language">{{ intro.script.text }}</p>
        <p v-else class="iq-faint">•••</p>
        <p v-if="intro.script.reading && !hide" class="iq-faint">{{ t('ai.intro.reading') }}: {{ intro.script.reading }}</p>
        <h3>{{ t('ai.intro.keyPoints') }}</h3>
        <ol><li v-for="k in intro.script.key_points" :key="k">{{ k }}</li></ol>
        <template v-if="intro.script.phrases.length"><h3>{{ t('ai.intro.phrases') }}</h3>
          <dl><template v-for="p in intro.script.phrases" :key="p.phrase"><dt :lang="intro.language">{{ p.phrase }}</dt><dd>{{ p.meaning }}</dd></template></dl></template>
      </section>
      <section class="iq-card practice">
        <h2>{{ t('ai.intro.practice') }}</h2>
        <label class="iq-row chk"><input v-model="hide" type="checkbox" /> {{ t('ai.intro.hideScript') }}</label>
        <MicButton v-model="transcript" :lang="intro.language" :start-label="t('ai.intro.record')" :stop-label="t('ai.intro.stop')" @stopped="duration = $event.durationMs" />
        <textarea v-model="transcript" class="iq-textarea" rows="5" :lang="intro.language" data-test="intro-transcript" />
        <button class="iq-btn iq-btn--primary" :disabled="busy || !transcript.trim()" data-test="intro-submit" @click="submit">{{ t('ai.intro.submit') }}</button>
        <div v-if="result" class="res" data-test="intro-result">
          <div class="metrics">
            <div><span class="iq-faint">{{ t('ai.intro.coverage') }}</span><strong>{{ Math.round(result.coverage * 100) }}%</strong></div>
            <div v-if="result.pace_per_min"><span class="iq-faint">{{ t('ai.intro.pace') }}</span><strong>{{ result.pace_per_min }}/min</strong><span v-if="result.pace_flag" class="iq-faint">{{ t(`results.paceFlag.${result.pace_flag}`) }}</span></div>
            <div><span class="iq-faint">{{ t('ai.intro.fillers') }}</span><strong>{{ result.fillers }}</strong></div>
            <div v-if="result.duration_vs_target"><span class="iq-faint">{{ t('ai.intro.vsTarget') }}</span><strong>{{ Math.round(result.duration_vs_target * 100) }}%</strong></div>
          </div>
          <ul class="kp"><li v-for="k in result.key_points" :key="k.point" :class="{ ok: k.covered }">{{ k.covered ? '✓' : '✗' }} {{ k.point }}</li></ul>
          <p>{{ result.feedback }}</p>
          <ul><li v-for="x in result.tips" :key="x">{{ x }}</li></ul>
        </div>
        <p v-if="intro.attempts.length" class="iq-faint">{{ t('ai.intro.attempts') }}: {{ intro.attempts.map((a) => Math.round(a.coverage * 100) + '%').join(' → ') }}</p>
      </section>
    </div>
  </div>
</template>

<style scoped>
.between { justify-content: space-between; }
.form { display: flex; flex-direction: column; gap: 14px; }
.form > .iq-btn { align-self: flex-start; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 12px; }
.cols { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; align-items: start; }
.script, .practice { display: flex; flex-direction: column; gap: 10px; }
.text { font-size: 17px; line-height: 1.8; white-space: pre-wrap; }
ol, ul { margin: 0; padding-left: 20px; }
dl { display: grid; grid-template-columns: auto 1fr; gap: 6px 12px; margin: 0; }
dt { font-weight: 700; } dd { margin: 0; color: var(--iq-muted); }
.chk { gap: 8px; font-size: 14px; }
.practice > .iq-btn { align-self: flex-start; }
.res { display: flex; flex-direction: column; gap: 10px; border-top: 1px solid var(--iq-border); padding-top: 12px; }
.metrics { display: grid; grid-template-columns: repeat(auto-fill, minmax(110px, 1fr)); gap: 10px; }
.metrics > div { display: flex; flex-direction: column; padding: 10px; border-radius: 10px; background: var(--iq-surface-2); }
.metrics strong { font-size: 18px; }
.kp { list-style: none; padding: 0; } .kp li { color: var(--iq-danger); } .kp li.ok { color: var(--iq-success); }
@media (max-width: 860px) { .cols { grid-template-columns: 1fr; } }
</style>
