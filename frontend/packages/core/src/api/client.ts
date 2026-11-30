// Typed API client for the InterviewIQ backend. Token comes from your auth store / IdP.
import type { CandidateAppearance, InterviewerAppearance } from '@iq/core/avatar/spec'
let BASE: string = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'
/** Mobile builds point at the deployed API at runtime (no localhost inside a phone). */
export const configureApi = (opts: { baseUrl: string }) => { BASE = opts.baseUrl.replace(/\/$/, '') }
/** Server-relative links (e.g. signed background URLs) → absolute. */
export const absUrl = (u: string) => (/^https?:/.test(u) ? u : `${BASE}${u}`)

let accessToken: string | null = null
export const setToken = (t: string | null) => { accessToken = t }
let onUnauthorized: (() => void) | null = null
export const setUnauthorizedHandler = (fn: () => void) => { onUnauthorized = fn }

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string) { super(message) }
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`)
  if (init.body && !(init.body instanceof FormData)) headers.set('Content-Type', 'application/json')
  const res = await fetch(`${BASE}${path}`, { ...init, headers })
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    if (res.status === 401 && accessToken) onUnauthorized?.()
    const detail = Array.isArray(body.detail) ? body.detail.map((d: any) => d.msg).join('; ') : body.detail
    throw new ApiError(res.status, body.error ?? 'http_error', body.message ?? detail ?? res.statusText)
  }
  return res.status === 204 ? (undefined as T) : res.json()
}

/** Poll an async resource (document parse, question generation, evaluation) until settled. */
export async function pollUntil<T extends { status: string }>(
  fetcher: () => Promise<T>,
  done: (x: T) => boolean = (x) => ['parsed', 'ready', 'done', 'failed'].includes(x.status),
  { intervalMs = 1500, timeoutMs = 120_000 } = {},
): Promise<T> {
  const start = Date.now()
  for (;;) {
    try {
      const x = await fetcher()
      if (done(x)) return x
    } catch (e) {
      if (!(e instanceof ApiError && e.status === 404)) throw e // 404 = not created yet
    }
    if (Date.now() - start > timeoutMs) throw new Error('Timed out')
    await new Promise((r) => setTimeout(r, intervalMs))
  }
}

// ---------------------------------------------------------------- types
export type Lang = 'vi' | 'en' | 'ja' | 'zh' | 'ko'
export interface DocumentOut { id: string; kind: 'cv' | 'jd'; filename: string; status: string; size_bytes: number; detected_language: string | null; profile: any; error: string | null; created_at: string }
export interface Question { id: string; position: number; type: string; competency: string; difficulty: number; text: string; extra: Record<string, any> }
export interface MatchAnalysis { fit_score: number; inferred_level: string; matched_skills: string[]; missing_skills: string[]; focus_competencies: string[]; summary: string }
export interface QuestionSet { id: string; domain: string; language: Lang; secondary_language: Lang | null; target_level: string | null; persona: string; style: string; status: string; match_analysis: MatchAnalysis | null; questions: Question[]; error: string | null; created_at: string }
export interface Interview { id: string; question_set_id: string; domain: string; language: Lang; secondary_language: Lang | null; mode: 'video' | 'voice' | 'text'; persona: string; style: string; interviewer_appearance: InterviewerAppearance | null; candidate_appearance: CandidateAppearance | null; status: string; started_at: string | null; ended_at: string | null; overall_score: number | null; created_at: string; panel?: string[] | null; onsite_id?: string | null; onsite_round?: number | null; delivery_metrics?: Record<string, any> | null }
export interface Turn { seq: number; role: 'interviewer' | 'candidate'; content: string; question_id: string | null; is_follow_up: boolean; speaker?: string | null }
export interface QuestionScore { question_id: string; position: number; question: string; competency: string; difficulty: number; score: number; evidence: string; strengths: string[]; improvements: string[]; better_answer: string; language_notes: string[] }
export interface Communication { unit: 'word' | 'char'; answers: number; avg_answer_length: number; filler_count: number; filler_per_100: number; pace_per_min: number | null; pace_flag: 'slow' | 'ok' | 'fast' | null; talk_ratio: number; video_mode?: string }
export interface Evaluation { status: string; error?: string | null; overall_score: number | null; competency_scores: Record<string, { name: string; score: number | null; questions: number }>; question_scores: QuestionScore[]; communication: Communication; feedback: { headline: string; strengths: string[]; improvements: string[]; next_steps: string[]; hiring_signal: string } }
export type AppearanceTarget = 'interviewer' | 'candidate'
export interface AppearancePreset { id: string; target: AppearanceTarget; name: string; persona: string | null; is_default: boolean; config: InterviewerAppearance | CandidateAppearance }
export interface BackgroundImage { id: string; width: number; height: number; size_bytes: number; url: string }
export interface ResolvedAppearance { interviewer: InterviewerAppearance; candidate: CandidateAppearance; candidate_background_url: string | null }
export interface AppearanceOptions { avatar: Record<string, { key: string; label: { vi: string; en: string } }[]>; scenes: { key: string; label: { vi: string; en: string } }[]; demeanors: { key: string; label: { vi: string; en: string } }[]; video_modes: { key: string; label: { vi: string; en: string } }[]; background_modes: { key: string; label: { vi: string; en: string } }[]; blur_radius: { min: number; max: number; default: number }; touch_up: Record<'brightness' | 'contrast' | 'warmth', { min: number; max: number; step: number; default: number }>; upload: { max_mb: number; types: string[] } }
export interface DomainInfo { key: string; name: string; levels: string[]; requires_secondary_language: boolean; competencies: { key: string; name: string }[] }
export interface Interviewer { key: string; name: string; title: string; appearance: InterviewerAppearance; expertise: string; personality: string; company_context: string; focus_competencies: string[]; languages: Lang[]; recommended_levels: string[]; default_style: string; voice: 'female' | 'male' }
export interface InterviewStyle { key: string; name: Record<'vi' | 'en', string>; description: Record<'vi' | 'en', string>; follow_ups: { min: number; max: number }; hints: boolean; difficulty_shift: number; question_count_multiplier: number; expected_answer: 'short' | 'normal' | 'long'; tags: string[] }
export interface PlanResource { id: string; source: 'roadmap.sh' | 'curated'; title: string; url: string | null; competency: string; est_hours: number; roadmap?: string; stage?: 'beginner' | 'intermediate' | 'advanced' | null; topics?: string[]; projects_url?: string | null; questions_url?: string | null }
export interface PlanTask { title: string; competency: string; est_hours: number; practice: string; resources: PlanResource[] }
export interface RoadmapRef { slug: string; title: string; url: string; projects_url: string | null; questions_url: string | null; stages: string[] }
export interface Gap { competency: string; name: string; current: number; target: number; priority: 'high' | 'medium' | 'low'; jd_skills: string[]; roadmaps: string[] }
export interface LearningPlan { id?: string; interview_id?: string; progress?: Record<string, { verified: boolean; score: number; at: string }>; status: string; gaps: Gap[]; plan: { summary: string; total_hours: number; roadmaps: RoadmapRef[]; source_note: string; milestone_check: string; weeks: { week: number; focus: string; goals: string[]; tasks: PlanTask[] }[] } }

// ---------------------------------------------------------------- endpoints
export const api = {
  devToken: (user_id: string) =>
    request<{ access_token: string }>('/auth/dev-token', { method: 'POST', body: JSON.stringify({ user_id }) }),
  uploadDocument(kind: 'cv' | 'jd', file: File) {
    const fd = new FormData(); fd.append('kind', kind); fd.append('file', file)
    return request<DocumentOut>('/documents', { method: 'POST', body: fd })
  },
  getDocument: (id: string) => request<DocumentOut>(`/documents/${id}`),
  /** persona/style omitted → backend auto-recommends the expert from the JD and uses its default style */
  createQuestionSet: (body: { cv_id?: string; jd_id?: string; domain: string; language: Lang; secondary_language?: Lang; target_level?: string; question_count?: number; persona?: string; style?: string }) =>
    request<QuestionSet>('/question-sets', { method: 'POST', body: JSON.stringify(body) }),
  getQuestionSet: (id: string) => request<QuestionSet>(`/question-sets/${id}`),
  /** persona/style override the question set's for this session (same questions, different expert/behaviour) */
  createInterview: (question_set_id: string, mode: Interview['mode'], overrides: {
    persona?: string; style?: string
    interviewer_appearance?: InterviewerAppearance; interviewer_preset_id?: string
    candidate_appearance?: CandidateAppearance; candidate_preset_id?: string
    panel?: string[]
  } = {}) =>
    request<Interview>('/interviews', { method: 'POST', body: JSON.stringify({ question_set_id, mode, ...overrides }) }),
  listInterviews: (before?: string, limit = 20) =>
    request<Interview[]>(`/interviews?limit=${limit}${before ? `&before=${before}` : ''}`),
  getInterview: (id: string) => request<Interview & { turns: Turn[] }>(`/interviews/${id}`),
  deleteInterview: (id: string) => request<void>(`/interviews/${id}`, { method: 'DELETE' }),
  endInterview: (id: string) => request<Interview>(`/interviews/${id}/end`, { method: 'POST' }),
  realtimeToken: (id: string) =>
    request<{ url: string; room: string; token: string; identity: string }>(`/interviews/${id}/realtime-token`, { method: 'POST' }),
  getEvaluation: (id: string) => request<Evaluation>(`/interviews/${id}/evaluation`),
  getLearningPlan: (id: string) => request<LearningPlan>(`/interviews/${id}/learning-plan`),
  appearance: {
    options: () => request<AppearanceOptions>('/appearance/options'),
    presets: (target?: AppearanceTarget) => request<AppearancePreset[]>(`/appearance/presets${target ? `?target=${target}` : ''}`),
    createPreset: (body: { target: AppearanceTarget; name: string; persona?: string | null; is_default?: boolean; config: InterviewerAppearance | CandidateAppearance }) =>
      request<AppearancePreset>('/appearance/presets', { method: 'POST', body: JSON.stringify(body) }),
    updatePreset: (id: string, body: { name?: string; is_default?: boolean; config?: InterviewerAppearance | CandidateAppearance }) =>
      request<AppearancePreset>(`/appearance/presets/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
    deletePreset: (id: string) => request<void>(`/appearance/presets/${id}`, { method: 'DELETE' }),
    uploadBackground: (file: File) => { const fd = new FormData(); fd.append('file', file); return request<BackgroundImage>('/appearance/backgrounds', { method: 'POST', body: fd }) },
    backgrounds: () => request<BackgroundImage[]>('/appearance/backgrounds'),
    deleteBackground: (id: string) => request<void>(`/appearance/backgrounds/${id}`, { method: 'DELETE' }),
    forInterview: (id: string) => request<ResolvedAppearance>(`/interviews/${id}/appearance`),
    patchInterview: (id: string, body: { interviewer?: InterviewerAppearance; candidate?: CandidateAppearance }) =>
      request<ResolvedAppearance>(`/interviews/${id}/appearance`, { method: 'PATCH', body: JSON.stringify(body) }),
  },
  meta: {
    languages: () => request<{ code: Lang; name: string; native_name: string }[]>('/meta/languages'),
    domains: () => request<DomainInfo[]>('/meta/domains'),
    interviewers: (domain: string, language?: Lang) =>
      request<Interviewer[]>(`/meta/interviewers?domain=${domain}${language ? `&language=${language}` : ''}`),
    styles: () => request<InterviewStyle[]>('/meta/styles'),
  },
}

/** Text-mode SSE (POST, so EventSource can't be used). Calls onEvent per server event. */
export async function streamSSE(path: string, body: unknown, onEvent: (event: string, data: any) => void) {
  const res = await fetch(`${BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!res.ok || !res.body) throw new ApiError(res.status, 'http_error', await res.text())
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader()
  let buf = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buf += value
    let i
    while ((i = buf.indexOf('\n\n')) >= 0) {
      const block = buf.slice(0, i); buf = buf.slice(i + 2)
      const ev = /event: (.*)/.exec(block)?.[1] ?? 'message'
      const data = /data: (.*)/.exec(block)?.[1]
      if (data) onEvent(ev, JSON.parse(data))
    }
  }
}
