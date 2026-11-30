export const fmtDate = (iso: string | null | undefined, locale: string) =>
  iso ? new Date(iso).toLocaleDateString(locale === 'vi' ? 'vi-VN' : 'en-GB', { day: '2-digit', month: '2-digit', year: 'numeric' }) : ''
export const fmtDateTime = (iso: string | null | undefined, locale: string) =>
  iso ? new Date(iso).toLocaleString(locale === 'vi' ? 'vi-VN' : 'en-GB', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) : ''
export const fmtClock = (ms: number) => {
  const s = Math.max(0, Math.floor(ms / 1000))
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
}
export const scoreTone = (score: number | null | undefined) =>
  score == null ? 'muted' : score >= 70 ? 'success' : score >= 50 ? 'warn' : 'danger'
export const statusTone = (status: string) =>
  ({ evaluated: 'success', live: 'primary', created: '', completed: 'warn', evaluating: 'warn', failed: 'danger', abandoned: '' } as Record<string, string>)[status] ?? ''
