<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useSessionStore } from '@iq/core/stores/session'

const route = useRoute()
const router = useRouter()
const { t, locale } = useI18n()
const session = useSessionStore()
const menuOpen = ref(false)
const bare = computed(() => !!route.meta.bare)

const links = computed(() => [
  { to: '/', icon: '◧', label: t('nav.dashboard') },
  { to: '/practice/new', icon: '＋', label: t('nav.practice') },
  { to: '/daily', icon: '⚡', label: t('ai.nav.hub') },
  { to: '/plan', icon: '🗺', label: t('nav.plan') },
])
const tools = computed(() => [
  { to: '/sdlc', icon: '🧭', label: t('ai.nav.sdlc') },
  { to: '/stories', icon: '📚', label: t('ai.nav.stories') },
  { to: '/onsite', icon: '🏢', label: t('ai.nav.onsite') },
  { to: '/interpretation', icon: '🈂️', label: t('ai.nav.interp') },
  { to: '/cv-doctor', icon: '🩺', label: t('ai.nav.cvDoctor') },
  { to: '/self-intro', icon: '👋', label: t('ai.nav.selfIntro') },
  { to: '/org', icon: '🏫', label: t('ai.nav.org') },
  { to: '/appearance', icon: '🎨', label: t('nav.appearance') },
])
const isActive = (to: string) => (to === '/' ? route.path === '/' : route.path === to || route.path.startsWith(to + '/'))
watch(locale, (l) => { localStorage.setItem('iq.locale', l); document.documentElement.lang = l }, { immediate: true })
watch(() => route.fullPath, () => { menuOpen.value = false })

async function logout() { await session.logout(); await router.push('/login') }
</script>

<template>
  <div v-if="bare" class="iq bare"><RouterView /></div>
  <div v-else class="iq shell" :class="{ open: menuOpen }">
    <aside class="side">
      <RouterLink to="/" class="brand"><span class="logo">IQ</span> InterviewIQ</RouterLink>
      <nav>
        <RouterLink v-for="l in links" :key="l.to" :to="l.to" class="nav-link" :class="{ active: isActive(l.to) }">
          <span class="ico">{{ l.icon }}</span>{{ l.label }}
        </RouterLink>
        <span class="nav-sec">{{ t('ai.nav.tools') }}</span>
        <RouterLink v-for="l in tools" :key="l.to" :to="l.to" class="nav-link" :class="{ active: isActive(l.to) }">
          <span class="ico">{{ l.icon }}</span>{{ l.label }}
        </RouterLink>
      </nav>
      <div class="side-foot">
        <div class="lang">
          <button :aria-pressed="locale === 'vi'" @click="locale = 'vi'">VI</button>
          <button :aria-pressed="locale === 'en'" @click="locale = 'en'">EN</button>
        </div>
        <div class="me">
          <span class="me-avatar">{{ (session.userId ?? '?').slice(0, 1).toUpperCase() }}</span>
          <span class="me-name">{{ session.userId }}</span>
        </div>
        <button class="iq-btn iq-btn--ghost logout" @click="logout">⎋ {{ t('nav.logout') }}</button>
      </div>
    </aside>
    <header class="topbar">
      <button class="iq-btn iq-btn--ghost burger" aria-label="Menu" @click="menuOpen = !menuOpen">☰</button>
      <RouterLink to="/" class="brand"><span class="logo">IQ</span> InterviewIQ</RouterLink>
    </header>
    <div class="scrim" @click="menuOpen = false" />
    <main class="main"><RouterView /></main>
  </div>
</template>

<style scoped>
.bare { height: 100vh; height: 100dvh; display: flex; flex-direction: column; }
.bare > :deep(*) { flex: 1; min-height: 0; }
.shell { display: grid; grid-template-columns: 248px 1fr; min-height: 100vh; }
.side { position: sticky; top: 0; height: 100vh; display: flex; flex-direction: column; gap: 24px; padding: 20px 14px; background: var(--iq-surface); border-right: 1px solid var(--iq-border); }
.brand { display: flex; align-items: center; gap: 10px; font-weight: 800; font-size: 17px; color: var(--iq-text); text-decoration: none; padding: 0 8px; }
.logo { width: 32px; height: 32px; border-radius: 9px; display: grid; place-items: center; background: var(--iq-primary); color: #fff; font-size: 13px; }
nav { display: flex; flex-direction: column; gap: 2px; overflow-y: auto; min-height: 0; }
.nav-sec { margin: 14px 12px 4px; font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: .06em; color: var(--iq-faint); }
.nav-link { display: flex; align-items: center; gap: 12px; padding: 9px 12px; border-radius: 10px; color: var(--iq-muted); text-decoration: none; font-weight: 600; }
.nav-link:hover { background: var(--iq-surface-2); color: var(--iq-text); }
.nav-link.active { background: var(--iq-primary-50); color: var(--iq-primary-600); }
.ico { width: 20px; text-align: center; }
.side-foot { margin-top: auto; display: flex; flex-direction: column; gap: 12px; }
.lang { display: inline-flex; border: 1px solid var(--iq-border); border-radius: 10px; overflow: hidden; align-self: flex-start; }
.lang button { border: 0; background: transparent; padding: 6px 12px; font: 600 13px var(--iq-font); cursor: pointer; color: var(--iq-muted); }
.lang button[aria-pressed="true"] { background: var(--iq-primary); color: #fff; }
.me { display: flex; align-items: center; gap: 10px; padding: 0 8px; min-width: 0; }
.me-avatar { width: 32px; height: 32px; flex: none; border-radius: 50%; display: grid; place-items: center; background: var(--iq-primary-50); color: var(--iq-primary-600); font-weight: 800; }
.me-name { font-size: 13px; color: var(--iq-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.logout { justify-content: flex-start; }
.main { min-width: 0; }
.topbar, .scrim { display: none; }
@media (max-width: 900px) {
  .shell { grid-template-columns: 1fr; }
  .topbar { display: flex; align-items: center; gap: 8px; position: sticky; top: 0; z-index: 20; padding: 8px 12px; background: var(--iq-surface); border-bottom: 1px solid var(--iq-border); }
  .side { position: fixed; z-index: 40; left: 0; top: 0; width: 264px; transform: translateX(-100%); transition: transform .2s ease; box-shadow: var(--iq-shadow-lg); }
  .open .side { transform: none; }
  .open .scrim { display: block; position: fixed; inset: 0; z-index: 30; background: rgb(15 20 30 / .35); }
}
</style>
