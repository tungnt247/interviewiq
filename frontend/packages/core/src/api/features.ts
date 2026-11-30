// API for the AI feature set (v0.6): practice, tutor, stories, onsite, coding, delivery,
// Comtor lab, CV doctor, self-intro, organisations.
import { request, type DocumentOut, type Lang, type QuestionScore } from '@iq/core/api/client'

const post = <T>(path: string, body?: unknown) => request<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) })
const patch = <T>(path: string, body: unknown) => request<T>(path, { method: 'PATCH', body: JSON.stringify(body) })
const del = (path: string) => request<void>(path, { method: 'DELETE' })

// ---------------------------------------------------------------- types
export interface Retake { id: string; question_id: string; answer: string; previous_score: number | null; score: number; result: { previous: QuestionScore | null; current: QuestionScore; delta: number; resolved: string[] }; created_at: string }
export interface Skill { competency: string; name: string; mastery: number | null; uncertainty: number | null; observations: number; trend: number | null; history: number[] }
export interface Skills { domain: string; skills: Skill[]; reviews_due: number; streak: number }
export interface DrillItem { kind: 'review' | 'new'; question: { text: string; competency: string; difficulty: number; type: string }; answer?: string; score?: number; feedback?: QuestionScore }
export interface Drill { id: string; day: string; domain: string; language: Lang; status: 'open' | 'done'; items: DrillItem[] }
export interface QuizQuestion { id: string; kind: 'mcq' | 'short'; prompt: string; options: string[]; answer_index?: number }
export interface QuizCheck { id: string; task_key: string; status: 'pending' | 'passed' | 'failed'; score: number | null; quiz: QuizQuestion[]; grading: { id: string; correct: boolean; feedback?: string; answer_index?: number }[] | null }
export interface Story { id: string; title: string; situation: string; task: string; action: string; result: string; competencies: string[]; missing: string[]; completeness: number; source_interview_id: string | null; language: string; created_at: string }
export interface StoryMatch { story_id: string; fit: number; reason: string; angle: string; story: Story }
export interface OnsiteRound { index: number; name: string; persona: string; persona_name: string; persona_title: string; style: string; focus: string; question_set_id: string; question_set_status: string | null; interview_id: string | null; status: 'pending' | 'in_progress' | 'done'; score: number | null }
export interface Onsite { id: string; domain: string; language: Lang; status: string; blueprint: { company_type: string; summary: string }; rounds: OnsiteRound[]; report: null | { overall_score: number | null; decision: string; summary: string; strengths: string[]; risks: string[]; per_round: string[] }; error: string | null; created_at: string }
export interface CodeReview { correctness: number; readability: number; complexity: string; bugs: string[]; edge_cases: string[]; summary: string; follow_up: string }
export interface RunResult { passed: number; total: number; results: { args: unknown[]; expected: unknown; got?: unknown; ok: boolean; error?: string }[]; error?: string | null }
export interface CodeSubmitOut { submission_id: string; review: CodeReview; utterances: { text: string; question_id: string | null; is_follow_up: boolean; speaker: string | null }[]; done: boolean }
export interface DeliveryMetrics { samples: number; speaking_time_s: number; face_visible_pct: number | null; eye_contact_pct: number | null; head_movement: number | null; pause_ratio: number; long_pauses: number; pitch_variability: number | null }
export interface DeliveryResult extends DeliveryMetrics { tips: { code: string; level: 'good' | 'warn' | 'info'; count?: number }[] }
export interface Term { term: string; reading: string; translation: string; category: string; note: string }
export interface Glossary { id: string; title: string; source_language: Lang; target_language: Lang; jd_id: string | null; terms: Term[] }
export interface InterpAttempt { text: string; latency_ms: number | null; latency: 'fast' | 'ok' | 'slow' | null; pace_per_min: number | null; terms_hit: string[]; terms_missed: string[]; term_rate: number | null; overall: number; accuracy: number; fluency: number; formality: number; omissions: string[]; additions: string[]; mistranslations: { source: string; wrong: string; better: string }[]; register_notes: string[]; back_translation: string; better_version: string }
export interface InterpItem { index: number; source_text: string; reference: string; key_terms: { term: string; translation: string }[]; context: string; attempts: InterpAttempt[] }
export interface InterpSession { id: string; source_language: Lang; target_language: Lang; level: string; topic: string; glossary_id: string | null; items: InterpItem[]; created_at: string }
export interface InterpStats { attempts: number; overall: number | null; accuracy: number | null; term_rate: number | null; latency_ms: number | null; recent: number[] }
export interface CvSuggestion { kind: 'add' | 'rewrite' | 'remove' | 'reorder'; section: string; original: string; suggestion: string; evidence: string; source: 'cv' | 'interview'; jd_requirement: string }
export interface CvReview { id: string; cv_id: string; jd_id: string | null; summary: string; suggestions: CvSuggestion[]; dropped_ungrounded: number; created_at: string }
export interface IntroAttempt { coverage: number; missed: string[]; transcript: string; key_points: { point: string; covered: boolean }[]; pace_per_min: number | null; pace_flag: 'slow' | 'ok' | 'fast' | null; fillers: number; duration_vs_target: number | null; feedback: string; tips: string[] }
export interface SelfIntro { id: string; language: Lang; duration_s: number; register: string; script: { text: string; key_points: string[]; phrases: { phrase: string; meaning: string }[]; reading: string }; attempts: IntroAttempt[]; created_at: string }
export interface Org { id: string; name: string; kind: string; role: 'admin' | 'mentor' | 'learner'; join_code: string | null }
export interface OrgMemberStat { user_id: string; display_name: string; role: string; sessions: number; avg_score: number | null; last_activity: string | null; weakest: { competency: string; mastery: number } | null }
export interface OrgDashboard { members: OrgMemberStat[]; open_reviews: number; summary: { learners: number; active: number; avg_score: number | null } }
export interface MentorComment { text: string; turn_seq?: number | null; highlight_index?: number | null; summary?: boolean; author: string; at: string }
export interface MentorReview { id: string; org_id: string; interview_id: string; learner_id: string; mentor_id: string | null; status: 'open' | 'in_review' | 'done'; highlights: { question_id: string; question: string; competency: string; ai_score: number; ai_evidence: string; ai_improvements: string[]; turn_seqs: number[] }[]; comments: MentorComment[]; note: string | null; created_at: string; turns?: { seq: number; role: string; content: string; question_id: string | null }[] }

// FEAT-001 SDLC simulation
export type SdlcStageKey = 'requirements' | 'design' | 'code_design' | 'implement' | 'test_cases' | 'deploy'
export interface SdlcStageResult { score: number; strengths: string[]; gaps: string[]; feedback: string; metric: { name: 'discovery' | 'coverage' | 'tests_passed'; value: number } | null; revealed: string[] }
export interface SdlcSession {
  id: string; role: 'backend' | 'frontend' | 'fullstack' | 'qa' | 'ba'; level: 'junior' | 'mid' | 'senior'; language: Lang; status: 'active' | 'completed'
  scenario: { title: string; brief: string; context: string; stakeholder: string; coding: { function_name: string; prompt: string; starter_code: string; tests: { args: unknown[]; expected: unknown }[] } }
  stages: { key: SdlcStageKey; status: 'locked' | 'active' | 'done'; result: SdlcStageResult | null }[]
  chat: { role: 'user' | 'stakeholder'; text: string }[]
  questions_left: number
  report: null | { overall: number; readiness: 'meets' | 'close' | 'below'; scores: Record<string, number>; summary: string; next_steps: string[] }
  hidden: null | { facts: { id: string; text: string; category: string }[]; test_checklist: { id: string; text: string; kind: string }[]; design_rubric: string[]; deploy_rubric: string[] }
  created_at: string
}

// ---------------------------------------------------------------- endpoints
export const ai = {
  sdlcList: () => request<SdlcSession[]>('/sdlc'),
  sdlcGet: (id: string) => request<SdlcSession>(`/sdlc/${id}`),
  sdlcCreate: (body: { role: SdlcSession['role']; level: SdlcSession['level']; language: Lang; jd_id?: string }) => post<SdlcSession>('/sdlc', body),
  sdlcAsk: (id: string, message: string) => post<{ reply: string; questions_left: number }>(`/sdlc/${id}/ask`, { message }),
  sdlcSubmit: (id: string, key: SdlcStageKey, body: { text: string; code?: string; run_result?: { passed: number; total: number } }) =>
    post<SdlcSession>(`/sdlc/${id}/stages/${key}/submit`, body),
  documents: (kind: 'cv' | 'jd') => request<DocumentOut[]>(`/documents?kind=${kind}&limit=20`),
  retake: (interviewId: string, questionId: string, answer: string) => post<Retake>(`/interviews/${interviewId}/questions/${questionId}/retake`, { answer }),
  retakes: (interviewId: string) => request<Retake[]>(`/interviews/${interviewId}/retakes`),
  skills: (today: string, domain?: string) => request<Skills>(`/skills?today=${today}${domain ? `&domain=${domain}` : ''}`),
  drillToday: (day: string) => post<Drill>('/drills/today', { day }),
  drillAnswer: (id: string, idx: number, answer: string) => post<Drill>(`/drills/${id}/items/${idx}/answer`, { answer }),
  quiz: (interviewId: string, taskKey: string) => post<QuizCheck>(`/interviews/${interviewId}/plan/tasks/${taskKey}/quiz`),
  submitQuiz: (id: string, answers: (string | number)[]) => post<QuizCheck>(`/quizzes/${id}/submit`, { answers }),
  askTutor: (interview_id: string, task_key: string, message: string, history: { role: 'user' | 'assistant'; content: string }[]) =>
    post<{ reply: string }>('/tutor/ask', { interview_id, task_key, message, history }),
  stories: () => request<Story[]>('/stories'),
  createStory: (s: Partial<Story>) => post<Story>('/stories', s),
  updateStory: (id: string, s: Partial<Story>) => patch<Story>(`/stories/${id}`, s),
  deleteStory: (id: string) => del(`/stories/${id}`),
  suggestStories: (question: string) => post<StoryMatch[]>('/stories/suggest', { question }),
  onsites: () => request<Onsite[]>('/onsite'),
  onsite: (id: string) => request<Onsite>(`/onsite/${id}`),
  createOnsite: (body: { cv_id?: string; jd_id?: string; domain: string; language: Lang; secondary_language?: Lang; max_rounds: number }) => post<Onsite>('/onsite', body),
  startRound: (id: string, n: number, mode: 'video' | 'voice' | 'text') => post<{ id: string }>(`/onsite/${id}/rounds/${n}/start`, { mode }),
  submitCode: (interviewId: string, body: { question_id: string; language: string; code: string; run_result?: RunResult; whiteboard_png_b64?: string }) =>
    post<CodeSubmitOut>(`/interviews/${interviewId}/code`, body),
  postDelivery: (interviewId: string, m: DeliveryMetrics) => post<DeliveryResult>(`/interviews/${interviewId}/delivery`, { ...m, consent: true }),
  glossaries: () => request<Glossary[]>('/interpretation/glossaries'),
  createGlossary: (body: { source_language: Lang; target_language: Lang; jd_id?: string; topic?: string; count?: number }) => post<Glossary>('/interpretation/glossaries', body),
  interpSessions: () => request<InterpSession[]>('/interpretation/sessions'),
  createInterpSession: (body: { source_language: Lang; target_language: Lang; level: string; topic: string; count: number; glossary_id?: string }) => post<InterpSession>('/interpretation/sessions', body),
  interpAttempt: (id: string, idx: number, body: { text: string; latency_ms?: number; duration_ms?: number }) => post<InterpAttempt>(`/interpretation/sessions/${id}/items/${idx}/attempts`, body),
  interpStats: () => request<InterpStats>('/interpretation/stats'),
  cvDoctor: (body: { cv_id: string; jd_id?: string; interview_ids?: string[]; language: Lang }) => post<CvReview>('/cv-doctor', body),
  cvReviews: () => request<CvReview[]>('/cv-doctor'),
  createIntro: (body: { cv_id?: string; jd_id?: string; language: Lang; duration_s: number; formality: 'casual' | 'polite' | 'formal' }) => post<SelfIntro>('/self-intro', body),
  intros: () => request<SelfIntro[]>('/self-intro'),
  introAttempt: (id: string, transcript: string, duration_ms?: number) => post<IntroAttempt>(`/self-intro/${id}/attempts`, { transcript, duration_ms }),
  myOrgs: () => request<Org[]>('/orgs/mine'),
  createOrg: (name: string, kind: string, display_name?: string) => post<Org>('/orgs', { name, kind, display_name }),
  joinOrg: (code: string, display_name?: string) => post<{ org_id: string; role: string }>('/orgs/join', { code, display_name }),
  orgDashboard: (id: string) => request<OrgDashboard>(`/orgs/${id}/dashboard`),
  setRole: (orgId: string, userId: string, role: string) => patch<{ role: string }>(`/orgs/${orgId}/members/${userId}`, { role }),
  reviewQueue: (orgId: string, status?: string) => request<MentorReview[]>(`/orgs/${orgId}/mentor-reviews${status ? `?status=${status}` : ''}`),
  requestReview: (interviewId: string, org_id: string, note?: string) => post<MentorReview>(`/interviews/${interviewId}/mentor-reviews`, { org_id, note }),
  reviewsFor: (interviewId: string) => request<MentorReview[]>(`/interviews/${interviewId}/mentor-reviews`),
  review: (id: string) => request<MentorReview>(`/mentor-reviews/${id}`),
  claimReview: (id: string) => post<MentorReview>(`/mentor-reviews/${id}/claim`),
  commentReview: (id: string, text: string, highlight_index?: number) => post<MentorReview>(`/mentor-reviews/${id}/comments`, { text, highlight_index }),
  completeReview: (id: string, summary?: string) => post<MentorReview>(`/mentor-reviews/${id}/complete`, { summary }),
}

/** User-local calendar day (drills are per local day, not UTC). */
export const localDay = (d = new Date()) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
