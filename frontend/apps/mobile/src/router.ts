import { createRouter, createWebHistory } from '@ionic/vue-router'
import type { Component } from 'vue'
import TabsPage from './pages/TabsPage.vue'

const ToolPage = () => import('./pages/ToolPage.vue')
const tool = (path: string, title: string, screen: () => Promise<Component | { default: Component }>, refresh = false) =>
  [{ path, component: ToolPage, props: true, meta: { title, screen, refresh } }]

export function createMobileRouter() {
  return createRouter({
    history: createWebHistory(),
    routes: [
      { path: '/', redirect: '/tabs/home' },
      { path: '/login', component: () => import('./pages/LoginPage.vue'), meta: { public: true } },
      {
        path: '/tabs/',
        component: TabsPage,
        children: [
          { path: '', redirect: '/tabs/home' },
          { path: 'home', component: () => import('./pages/HomePage.vue') },
          { path: 'practice', component: () => import('./pages/PracticePage.vue') },
          { path: 'daily', component: () => import('./pages/DailyPage.vue') },
          { path: 'plan', component: () => import('./pages/PlanPage.vue') },
          { path: 'profile', component: () => import('./pages/ProfilePage.vue') },
        ],
      },
      // Pushed over the tabs (full screen, swipe-back on iOS).
      { path: '/interview/:id', component: () => import('./pages/InterviewPage.vue'), props: true },
      { path: '/results/:id', component: () => import('./pages/ResultsPage.vue'), props: true },
      { path: '/appearance', component: () => import('./pages/AppearancePage.vue') },
      // AI tools — one generic Ionic page wrapping each shared screen.
      ...tool('/drill', 'ai.drill.title', () => import('@iq/core/screens/ai/DrillScreen.vue')),
      ...tool('/stories', 'ai.nav.stories', () => import('@iq/core/screens/ai/StoryBankScreen.vue')),
      ...tool('/onsite', 'ai.nav.onsite', () => import('@iq/core/screens/ai/OnsiteScreen.vue'), true),
      ...tool('/onsite/:id', 'ai.nav.onsite', () => import('@iq/core/screens/ai/OnsiteScreen.vue'), true),
      ...tool('/interpretation', 'ai.nav.interp', () => import('@iq/core/screens/ai/InterpretationLabScreen.vue')),
      ...tool('/cv-doctor', 'ai.nav.cvDoctor', () => import('@iq/core/screens/ai/CvDoctorScreen.vue')),
      ...tool('/self-intro', 'ai.nav.selfIntro', () => import('@iq/core/screens/ai/SelfIntroScreen.vue')),
      ...tool('/sdlc', 'ai.nav.sdlc', () => import('@iq/core/screens/ai/SdlcScreen.vue'), true),
      ...tool('/sdlc/:id', 'ai.nav.sdlc', () => import('@iq/core/screens/ai/SdlcScreen.vue')),
      ...tool('/org', 'ai.nav.org', () => import('@iq/core/screens/ai/OrgScreen.vue')),
      ...tool('/mentor-reviews/:id', 'ai.mentor.title', () => import('@iq/core/screens/ai/MentorReviewScreen.vue')),
    ],
  })
}
