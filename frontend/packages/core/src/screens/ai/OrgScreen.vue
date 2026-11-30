<script setup lang="ts">
// Organisations (B2B): create/join, admin/mentor dashboard (aggregates only), review queue.
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ai, type MentorReview, type Org, type OrgDashboard } from '@iq/core/api/features'
import { useNav } from '@iq/core/nav'
import { fmtDate, fmtDateTime, scoreTone } from '@iq/core/ui/format'

const { t, locale } = useI18n()
const nav = useNav()
const orgs = ref<Org[]>([])
const org = ref<Org | null>(null)
const dash = ref<OrgDashboard | null>(null)
const queue = ref<MentorReview[]>([])
const error = ref('')
const busy = ref(false)
const createForm = ref({ name: '', kind: 'center', display_name: '' })
const joinForm = ref({ code: '', display_name: '' })

onMounted(load)
async function load() {
  try { orgs.value = await ai.myOrgs(); if (orgs.value.length) await open(org.value ? orgs.value.find((o) => o.id === org.value!.id) ?? orgs.value[0] : orgs.value[0]) }
  catch (e: any) { error.value = e?.message ?? t('common.error') }
}
async function open(o: Org) {
  org.value = o; dash.value = null; queue.value = []
  if (o.role === 'learner') return
  try { [dash.value, queue.value] = await Promise.all([ai.orgDashboard(o.id), ai.reviewQueue(o.id)]) } catch (e: any) { error.value = e?.message ?? t('common.error') }
}
async function act(fn: () => Promise<unknown>) {
  busy.value = true; error.value = ''
  try { await fn(); await load() } catch (e: any) { error.value = e?.message ?? t('common.error') } finally { busy.value = false }
}
const create = () => act(async () => { const o = await ai.createOrg(createForm.value.name, createForm.value.kind, createForm.value.display_name || undefined); org.value = o; createForm.value.name = '' })
const join = () => act(async () => { await ai.joinOrg(joinForm.value.code.trim(), joinForm.value.display_name || undefined); joinForm.value.code = '' })
const setRole = (uid: string, role: string) => act(() => ai.setRole(org.value!.id, uid, role))
</script>

<template>
  <div class="iq iq-screen">
    <header class="iq-app-hide"><h1>{{ t('ai.org.title') }}</h1><p class="iq-muted">{{ t('ai.org.subtitle') }}</p></header>
    <p v-if="error" class="iq-error">{{ error }}</p>

    <div class="iq-row">
      <button v-for="o in orgs" :key="o.id" class="iq-choice sm" :aria-pressed="org?.id === o.id" @click="open(o)">{{ o.name }} · {{ t(`ai.org.role.${o.role}`) }}</button>
    </div>
    <p v-if="!orgs.length" class="iq-muted">{{ t('ai.org.empty') }}</p>

    <template v-if="org">
      <section class="iq-card">
        <div class="iq-row between">
          <h2>{{ org.name }}</h2>
          <span v-if="org.join_code" class="iq-pill iq-pill--primary code" data-test="join-code">{{ t('ai.org.joinCode', { code: org.join_code }) }}</span>
        </div>
        <p class="iq-faint">🔒 {{ t('ai.org.privacy') }}</p>
      </section>
      <template v-if="dash">
        <div class="kpis">
          <div class="iq-card"><span class="iq-faint">{{ t('ai.org.learners') }}</span><strong>{{ dash.summary.learners }}</strong></div>
          <div class="iq-card"><span class="iq-faint">{{ t('ai.org.active') }}</span><strong>{{ dash.summary.active }}</strong></div>
          <div class="iq-card"><span class="iq-faint">{{ t('ai.org.avg') }}</span><strong>{{ dash.summary.avg_score ?? '–' }}</strong></div>
          <div class="iq-card"><span class="iq-faint">{{ t('ai.org.openReviews') }}</span><strong>{{ dash.open_reviews }}</strong></div>
        </div>
        <section class="iq-card scroll">
          <table class="tbl" data-test="org-members">
            <thead><tr><th>{{ t('ai.org.member') }}</th><th>{{ t('ai.org.sessions') }}</th><th>{{ t('ai.org.avg') }}</th><th>{{ t('ai.org.weakest') }}</th><th>{{ t('ai.org.last') }}</th><th v-if="org.role === 'admin'">{{ t('ai.org.setRole') }}</th></tr></thead>
            <tbody>
              <tr v-for="m in dash.members" :key="m.user_id">
                <td><strong>{{ m.display_name }}</strong><br /><span class="iq-faint">{{ t(`ai.org.role.${m.role}`) }}</span></td>
                <td>{{ m.sessions }}</td>
                <td><span :class="`tone-${scoreTone(m.avg_score)}`">{{ m.avg_score ?? '–' }}</span></td>
                <td>{{ m.weakest ? `${m.weakest.competency} (${m.weakest.mastery})` : '–' }}</td>
                <td>{{ fmtDate(m.last_activity, locale) || '–' }}</td>
                <td v-if="org.role === 'admin'">
                  <select class="iq-select sm-sel" :value="m.role" @change="setRole(m.user_id, ($event.target as HTMLSelectElement).value)">
                    <option v-for="r in ['learner', 'mentor', 'admin']" :key="r" :value="r">{{ t(`ai.org.role.${r}`) }}</option>
                  </select>
                </td>
              </tr>
            </tbody>
          </table>
        </section>
        <section class="iq-card">
          <h3>{{ t('ai.org.queue') }}</h3>
          <ul class="queue">
            <li v-for="r in queue" :key="r.id">
              <span class="iq-pill" :class="{ 'iq-pill--warn': r.status === 'open', 'iq-pill--primary': r.status === 'in_review', 'iq-pill--success': r.status === 'done' }">{{ t(`ai.mentor.status.${r.status}`) }}</span>
              <span>{{ dash.members.find((m) => m.user_id === r.learner_id)?.display_name ?? r.learner_id }}</span>
              <span class="iq-faint">{{ r.highlights.length }} ⚑ · {{ fmtDateTime(r.created_at, locale) }}</span>
              <button class="iq-btn" :data-test="`review-open-${r.id}`" @click="nav.tool('review', r.id)">{{ t('ai.org.open') }}</button>
            </li>
          </ul>
        </section>
      </template>
    </template>

    <div class="forms">
      <form class="iq-card form" @submit.prevent="join">
        <h3>{{ t('ai.org.join') }}</h3>
        <input v-model="joinForm.code" class="iq-input" :placeholder="t('ai.org.code')" data-test="join-input" />
        <input v-model="joinForm.display_name" class="iq-input" :placeholder="t('ai.org.displayName')" />
        <button class="iq-btn iq-btn--primary" :disabled="busy || joinForm.code.trim().length < 4">{{ t('ai.org.join') }}</button>
      </form>
      <form class="iq-card form" @submit.prevent="create">
        <h3>{{ t('ai.org.create') }}</h3>
        <input v-model="createForm.name" class="iq-input" :placeholder="t('ai.org.name')" data-test="org-name" />
        <select v-model="createForm.kind" class="iq-select"><option v-for="k in ['school', 'center', 'company']" :key="k" :value="k">{{ t(`ai.org.kinds.${k}`) }}</option></select>
        <input v-model="createForm.display_name" class="iq-input" :placeholder="t('ai.org.displayName')" />
        <button class="iq-btn" :disabled="busy || createForm.name.trim().length < 2" data-test="org-create">{{ t('ai.org.create') }}</button>
      </form>
    </div>
  </div>
</template>

<style scoped>
.between { justify-content: space-between; }
.sm { padding: 8px 12px; }
.code { font-size: 14px; letter-spacing: .05em; }
.kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
.kpis .iq-card { display: flex; flex-direction: column; gap: 4px; padding: 14px 16px; }
.kpis strong { font-size: 24px; }
.scroll { overflow-x: auto; }
.tbl { width: 100%; border-collapse: collapse; font-size: 14px; }
.tbl th { text-align: left; color: var(--iq-muted); font-weight: 600; padding: 8px; border-bottom: 1px solid var(--iq-border); }
.tbl td { padding: 10px 8px; border-bottom: 1px solid var(--iq-border); vertical-align: top; }
.sm-sel { min-height: 34px; padding: 4px 8px; width: auto; }
.tone-success { color: var(--iq-success); font-weight: 700; } .tone-warn { color: var(--iq-warn); font-weight: 700; } .tone-danger { color: var(--iq-danger); font-weight: 700; }
.queue { list-style: none; margin: 10px 0 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
.queue li { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; padding: 10px; border: 1px solid var(--iq-border); border-radius: 10px; }
.queue li .iq-btn { margin-left: auto; }
.forms { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.form { display: flex; flex-direction: column; gap: 10px; }
@media (max-width: 760px) { .kpis { grid-template-columns: 1fr 1fr; } .forms { grid-template-columns: 1fr; } }
</style>
