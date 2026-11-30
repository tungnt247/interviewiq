// Appearance editor state: options catalog, presets, uploaded backgrounds, current drafts.
import { defineStore } from 'pinia'
import { api, type AppearanceOptions, type AppearancePreset, type BackgroundImage } from '@iq/core/api/client'
import { DEFAULT_AVATAR, type CandidateAppearance, type InterviewerAppearance } from '@iq/core/avatar/spec'

export const defaultCandidate = (): CandidateAppearance => ({
  video_mode: 'camera', avatar: null, avatar_background: 'plain_light',
  background: { mode: 'none', blur_radius: 10, scene: null, image_id: null },
  touch_up: { brightness: 0, contrast: 0, warmth: 0 }, mirror_self_view: true,
})
export const defaultInterviewer = (): InterviewerAppearance => ({
  renderer: 'illustrated', avatar: { ...DEFAULT_AVATAR }, background: 'modern_office', demeanor: 'neutral',
})

export const useAppearanceStore = defineStore('appearance', {
  state: () => ({
    options: null as AppearanceOptions | null,
    presets: [] as AppearancePreset[],
    backgrounds: [] as BackgroundImage[],
    interviewer: defaultInterviewer(),
    candidate: defaultCandidate(),
    persona: null as string | null, // expert the interviewer look is being edited for
  }),
  getters: {
    interviewerPresets: (s) => s.presets.filter((p) => p.target === 'interviewer' && (!p.persona || p.persona === s.persona)),
    candidatePresets: (s) => s.presets.filter((p) => p.target === 'candidate'),
  },
  actions: {
    async load() {
      const [options, presets, backgrounds] = await Promise.all([api.appearance.options(), api.appearance.presets(), api.appearance.backgrounds()])
      Object.assign(this, { options, presets, backgrounds })
      const myDefault = presets.find((p) => p.target === 'candidate' && p.is_default)
      if (myDefault) this.candidate = structuredClone(myDefault.config as CandidateAppearance)
    },
    /** Start editing from an expert's current look (e.g. from GET /interviews/{id}/appearance). */
    editInterviewer(persona: string | null, look: InterviewerAppearance) {
      this.persona = persona
      this.interviewer = structuredClone(look)
    },
    applyPreset(p: AppearancePreset) {
      if (p.target === 'interviewer') this.interviewer = structuredClone(p.config as InterviewerAppearance)
      else this.candidate = structuredClone(p.config as CandidateAppearance)
    },
    async savePreset(target: 'interviewer' | 'candidate', name: string, opts: { isDefault?: boolean; forPersona?: boolean } = {}) {
      const p = await api.appearance.createPreset({
        target, name, is_default: !!opts.isDefault,
        persona: target === 'interviewer' && opts.forPersona ? this.persona : null,
        config: target === 'interviewer' ? this.interviewer : this.candidate,
      })
      this.presets = await api.appearance.presets() // defaults may have moved
      return p
    },
    async deletePreset(id: string) {
      await api.appearance.deletePreset(id)
      this.presets = this.presets.filter((p) => p.id !== id)
    },
    async uploadBackground(file: File) {
      const max = (this.options?.upload.max_mb ?? 5) * 1024 * 1024
      if (file.size > max) throw new Error(`Ảnh tối đa ${this.options?.upload.max_mb ?? 5} MB`)
      const img = await api.appearance.uploadBackground(file)
      this.backgrounds.push(img)
      this.candidate.background = { ...this.candidate.background, mode: 'image', image_id: img.id }
      return img
    },
    async deleteBackground(id: string) {
      await api.appearance.deleteBackground(id)
      this.backgrounds = this.backgrounds.filter((b) => b.id !== id)
      if (this.candidate.background.image_id === id) this.candidate.background = { ...this.candidate.background, mode: 'none', image_id: null }
    },
    setVideoMode(mode: CandidateAppearance['video_mode']) {
      this.candidate.video_mode = mode
      if (mode === 'avatar' && !this.candidate.avatar) this.candidate.avatar = { ...DEFAULT_AVATAR }
    },
  },
})
