<script setup lang="ts">
// Learner → "ask a mentor": AI pre-selects the weakest moments; transcript is shared with
// the org's mentors only through this explicit request.
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ai, type MentorReview, type Org } from '@iq/core/api/features'
import { useNav } from '@iq/core/nav'

const props = defineProps<{ interviewId: string }>()
const { t } = useI18n()
const nav = useNav()
const orgs = ref<Org[]>([])
const reviews = ref<MentorReview[]>([])
const orgId = ref('')
const note = ref('')
const busy = ref(false)
const error = ref('')
onMounted(async () => {
  try {
    ;[orgs.value, reviews.value] = await Promise.all([ai.myOrgs(), ai.reviewsFor(props.interviewId)])
    orgId.value = orgs.value[0]?.id ?? ''
  } catch { /* optional feature */ }
})
async function send() {
  busy.value = true; error.value = ''
  try { reviews.value = [await ai.requestReview(props.interviewId, orgId.value, note.value || undefined), ...reviews.value]; note.value = '' }
  catch (e: any) { error.value = e?.message ?? t('common.error') } finally { busy.value = false }
}
</script>

<template>
  <section class="iq-card mr">
    <h2>🧑‍🏫 {{ t('ai.mentor.request') }}</h2>
    <ul v-if="reviews.length" class="list">
      <li v-for="r in reviews" :key="r.id">
        <span class="iq-pill" :class="{ 'iq-pill--warn': r.status === 'open', 'iq-pill--primary': r.status === 'in_review', 'iq-pill--success': r.status === 'done' }">{{ t(`ai.mentor.status.${r.status}`) }}</span>
        <span class="iq-faint">{{ r.highlights.length }} ⚑ · {{ r.comments.length }} 💬</span>
        <button class="iq-btn sm" @click="nav.tool('review', r.id)">{{ t('ai.org.open') }}</button>
      </li>
    </ul>
    <p v-if="!orgs.length" class="iq-faint">{{ t('ai.mentor.noOrg') }} <a href="#" @click.prevent="nav.tool('org')">{{ t('ai.nav.org') }} →</a></p>
    <form v-else-if="!reviews.some((r) => r.status !== 'done')" class="iq-stack" @submit.prevent="send">
      <select v-if="orgs.length > 1" v-model="orgId" class="iq-select"><option v-for="o in orgs" :key="o.id" :value="o.id">{{ o.name }}</option></select>
      <textarea v-model="note" class="iq-textarea" rows="2" :placeholder="t('ai.mentor.note')" />
      <button class="iq-btn iq-btn--primary" :disabled="busy" data-test="mentor-request">{{ t('ai.mentor.request') }}</button>
    </form>
    <p v-if="error" class="iq-error">{{ error }}</p>
  </section>
</template>

<style scoped>
.mr { display: flex; flex-direction: column; gap: 12px; }
.list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
.list li { display: flex; gap: 10px; align-items: center; }
.sm { min-height: 32px; padding: 0 12px; font-size: 13px; margin-left: auto; }
.iq-stack > .iq-btn { align-self: flex-start; }
</style>
