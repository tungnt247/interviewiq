// Screens are router-agnostic: each app (web router / Ionic router) provides this.
import { inject, type InjectionKey } from 'vue'

export interface IqNav {
  dashboard(): void
  newPractice(): void
  interview(id: string): void
  results(id: string): void
  plan(): void
  appearance(): void
  /** AI tools (v0.6). id = onsite loop / mentor review id where relevant. */
  tool(name: ToolName, id?: string): void
  back(): void
}
export type ToolName = 'hub' | 'drill' | 'stories' | 'onsite' | 'interp' | 'cvDoctor' | 'selfIntro' | 'org' | 'review' | 'sdlc'
export const NAV_KEY: InjectionKey<IqNav> = Symbol('iq-nav')
export function useNav(): IqNav {
  const nav = inject(NAV_KEY)
  if (!nav) throw new Error('IqNav not provided — call app.provide(NAV_KEY, …)')
  return nav
}
