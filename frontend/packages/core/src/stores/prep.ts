// Prep wizard: upload CV/JD → setup → interviewer expert → style → generate → start.
import { defineStore } from 'pinia'
import {
  api, pollUntil,
  type DocumentOut, type DomainInfo, type Interview, type Interviewer, type InterviewStyle, type Lang, type QuestionSet,
} from '@iq/core/api/client'
import type { CandidateAppearance, InterviewerAppearance } from '@iq/core/avatar/spec'

export type Step = 'docs' | 'setup' | 'expert' | 'style' | 'review'
export const STEPS: Step[] = ['docs', 'setup', 'expert', 'style', 'review']

export const usePrepStore = defineStore('prep', {
  state: () => ({
    step: 'docs' as Step,
    cv: null as DocumentOut | null,
    jd: null as DocumentOut | null,
    uploading: { cv: false, jd: false },
    uploadError: { cv: '', jd: '' },
    domains: [] as DomainInfo[],
    languages: [] as { code: Lang; name: string; native_name: string }[],
    interviewers: [] as Interviewer[],
    styles: [] as InterviewStyle[],
    domain: 'it',
    language: 'vi' as Lang,
    secondaryLanguage: null as Lang | null,
    level: null as string | null,
    questionCount: 8,
    persona: null as string | null,   // null = recommended by the backend from the JD
    style: null as string | null,     // null = the expert's default style
    mode: 'video' as Interview['mode'],
    interviewerLook: null as InterviewerAppearance | null, // optional overrides
    candidateLook: null as CandidateAppearance | null,
    panel: [] as string[],            // extra interviewers (panel interview, max 2)
    questionSet: null as QuestionSet | null,
    generating: false,
    error: '',
  }),
  getters: {
    domainInfo: (s) => s.domains.find((d) => d.key === s.domain) ?? null,
    canLeaveDocs: (s) => (s.cv?.status === 'parsed' || s.jd?.status === 'parsed') && !s.uploading.cv && !s.uploading.jd,
    selectedInterviewer: (s) => s.interviewers.find((p) => p.key === s.persona) ?? null,
    stepIndex: (s) => STEPS.indexOf(s.step),
  },
  actions: {
    reset() { this.$reset() },
    async loadMeta() {
      if (this.domains.length) return
      const [domains, languages, styles] = await Promise.all([api.meta.domains(), api.meta.languages(), api.meta.styles()])
      Object.assign(this, { domains, languages, styles })
    },
    async loadInterviewers() {
      this.interviewers = await api.meta.interviewers(this.domain, this.language)
      if (this.persona && !this.interviewers.some((p) => p.key === this.persona)) this.persona = null
    },
    async upload(kind: 'cv' | 'jd', file: File) {
      this.uploading[kind] = true
      this.uploadError[kind] = ''
      try {
        const doc = await api.uploadDocument(kind, file)
        const parsed = await pollUntil(() => api.getDocument(doc.id), undefined, { intervalMs: 1000 })
        if (parsed.status === 'failed') this.uploadError[kind] = parsed.error ?? 'Parse failed'
        else {
          this[kind] = parsed
          // A Comtor JD → switch the field automatically.
          if (kind === 'jd' && parsed.profile?.domain && this.domains.some((d) => d.key === parsed.profile.domain)) this.setDomain(parsed.profile.domain)
        }
      } catch (e: any) {
        this.uploadError[kind] = e?.message ?? String(e)
      } finally {
        this.uploading[kind] = false
      }
    },
    clear(kind: 'cv' | 'jd') { this[kind] = null },
    setDomain(key: string) {
      this.domain = key
      this.level = null
      const info = this.domains.find((d) => d.key === key)
      if (info?.requires_secondary_language) {
        if (this.language === 'vi') this.language = 'ja'
        this.secondaryLanguage ??= 'vi'
      } else this.secondaryLanguage = null
    },
    go(step: Step) { this.step = step },
    togglePanel(key: string) {
      this.panel = this.panel.includes(key) ? this.panel.filter((k) => k !== key) : [...this.panel, key].slice(0, 2)
    },
    async generate() {
      this.generating = true
      this.error = ''
      try {
        const qs = await api.createQuestionSet({
          cv_id: this.cv?.id, jd_id: this.jd?.id, domain: this.domain, language: this.language,
          secondary_language: this.secondaryLanguage ?? undefined, target_level: this.level ?? undefined,
          question_count: this.questionCount,
          ...(this.persona ? { persona: this.persona } : {}),
          ...(this.style ? { style: this.style } : {}),
        })
        this.questionSet = await pollUntil(() => api.getQuestionSet(qs.id), undefined, { intervalMs: 1200 })
        if (this.questionSet.status !== 'ready') throw new Error(this.questionSet.error ?? 'Generation failed')
        this.persona = this.questionSet.persona // resolved (auto-recommended) expert
        this.style = this.questionSet.style
        this.step = 'review'
      } catch (e: any) {
        this.error = e?.message ?? String(e)
      } finally {
        this.generating = false
      }
    },
    async startInterview(): Promise<Interview> {
      return api.createInterview(this.questionSet!.id, this.mode, {
        ...(this.interviewerLook ? { interviewer_appearance: this.interviewerLook } : {}),
        ...(this.candidateLook ? { candidate_appearance: this.candidateLook } : {}),
        ...(this.panel.length ? { panel: this.panel } : {}),
      })
    },
  },
})
