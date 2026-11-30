import { createApp } from 'vue'
import { createPinia } from 'pinia'
import '@iq/core/ui/theme.css'
import './web.css'
import { createIqI18n, type UiLocale } from '@iq/core/i18n/index'
import { NAV_KEY, type ToolName } from '@iq/core/nav'
import { setPlatform, webPlatform } from '@iq/core/platform'
import { useSessionStore } from '@iq/core/stores/session'
import App from './App.vue'
import { createWebRouter } from './router'

setPlatform(webPlatform)

const saved = localStorage.getItem('iq.locale') as UiLocale | null
const i18n = createIqI18n(saved ?? (navigator.language.startsWith('vi') ? 'vi' : 'en'))
const pinia = createPinia()
const router = createWebRouter()

// Auth guard (registered before app.use(router), which starts the first navigation): restore the session once, then gate everything but /login.
router.beforeEach(async (to) => {
  const session = useSessionStore(pinia)
  await session.restore()
  if (!to.meta.public && !session.isAuthenticated) return { path: '/login', query: { next: to.fullPath } }
  if (to.path === '/login' && session.isAuthenticated) return '/'
})

function webToolPath(name: ToolName, id?: string) {
  const paths: Record<ToolName, string> = {
    hub: '/daily', drill: '/daily/drill', stories: '/stories', onsite: id ? `/onsite/${id}` : '/onsite', interp: '/interpretation',
    cvDoctor: '/cv-doctor', selfIntro: '/self-intro', org: '/org', review: `/mentor-reviews/${id}`,
    sdlc: id ? `/sdlc/${id}` : '/sdlc',
  }
  return paths[name]
}

const app = createApp(App)
app.use(pinia).use(i18n).use(router)
app.provide(NAV_KEY, {
  dashboard: () => router.push('/'),
  newPractice: () => router.push('/practice/new'),
  interview: (id) => router.push(`/interview/${id}`),
  results: (id) => router.push(`/results/${id}`),
  plan: () => router.push('/plan'),
  appearance: () => router.push('/appearance'),
  tool: (name: ToolName, id?: string) => router.push(webToolPath(name, id)),
  back: () => (window.history.length > 1 ? router.back() : router.push('/')),
})

// A 401 mid-session (expired token) → back to login.
useSessionStore(pinia).$subscribe((_, state) => {
  if (!state.token && !router.currentRoute.value.meta.public) void router.push('/login')
})

app.mount('#app')
