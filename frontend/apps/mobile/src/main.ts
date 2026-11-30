import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { IonicVue } from '@ionic/vue'
import { Capacitor } from '@capacitor/core'
import { StatusBar, Style } from '@capacitor/status-bar'

import '@ionic/vue/css/core.css'
import '@ionic/vue/css/normalize.css'
import '@ionic/vue/css/structure.css'
import '@ionic/vue/css/typography.css'
import '@ionic/vue/css/padding.css'
import '@ionic/vue/css/display.css'
import '@iq/core/ui/theme.css'
import './theme.css'

import { configureApi } from '@iq/core/api/client'
import { createIqI18n, type UiLocale } from '@iq/core/i18n/index'
import { NAV_KEY, type ToolName } from '@iq/core/nav'
import { setPlatform } from '@iq/core/platform'
import { useSessionStore } from '@iq/core/stores/session'
import App from './App.vue'
import { capacitorPlatform } from './platform'
import { createMobileRouter } from './router'

setPlatform(capacitorPlatform)
if (import.meta.env.VITE_API_URL) configureApi({ baseUrl: import.meta.env.VITE_API_URL })

async function boot() {
  const savedLocale = (await capacitorPlatform.storage.get('iq.locale')) as UiLocale | null
  const i18n = createIqI18n(savedLocale ?? (navigator.language.startsWith('vi') ? 'vi' : 'en'))
  const pinia = createPinia()
  const router = createMobileRouter()

  // Restore the session and register the guard BEFORE app.use(router): installing the
  // router triggers the initial navigation, which must already be guarded.
  const session = useSessionStore(pinia)
  await session.restore()
  router.beforeEach((to) => {
    if (!to.meta.public && !session.isAuthenticated) return '/login'
    if (to.path === '/login' && session.isAuthenticated) return '/tabs/home'
  })
  session.$subscribe((_, s) => { if (!s.token) void router.replace('/login') })

  const app = createApp(App).use(IonicVue, { mode: Capacitor.getPlatform() === 'android' ? 'md' : 'ios' }).use(pinia).use(i18n).use(router)
  app.provide(NAV_KEY, {
    dashboard: () => router.replace('/tabs/home'),
    newPractice: () => router.push('/tabs/practice'),
    interview: (id) => router.push(`/interview/${id}`),
    results: (id) => router.replace(`/results/${id}`),
    plan: () => router.push('/tabs/plan'),
    appearance: () => router.push('/appearance'),
    tool: (name: ToolName, id?: string) => {
      const paths: Record<ToolName, string> = {
        hub: '/tabs/daily', drill: '/drill', stories: '/stories', onsite: id ? `/onsite/${id}` : '/onsite', interp: '/interpretation',
        cvDoctor: '/cv-doctor', selfIntro: '/self-intro', org: '/org', review: `/mentor-reviews/${id}`,
        sdlc: id ? `/sdlc/${id}` : '/sdlc',
      }
      return name === 'hub' ? router.replace(paths.hub) : router.push(paths[name])
    },
    back: () => router.back(),
  })


  if (Capacitor.isNativePlatform()) void StatusBar.setStyle({ style: Style.Light }).catch(() => {})
  await router.isReady()
  app.mount('#app')
}

void boot()
