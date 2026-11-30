import { createRouter, createWebHistory } from 'vue-router'

// Route-level code splitting: each screen is its own chunk.
export function createWebRouter() {
  return createRouter({
    history: createWebHistory(),
    scrollBehavior: () => ({ top: 0 }),
    routes: [
      { path: '/login', component: () => import('./pages/LoginPage.vue'), meta: { public: true, bare: true } },
      { path: '/', component: () => import('@iq/core/screens/DashboardScreen.vue') },
      { path: '/practice/new', component: () => import('@iq/core/screens/PrepWizardScreen.vue') },
      // Full-screen, no sidebar: nothing should distract during the interview.
      { path: '/interview/:id', component: () => import('@iq/core/screens/InterviewScreen.vue'), props: true, meta: { bare: true } },
      { path: '/results/:id', component: () => import('@iq/core/screens/ResultsScreen.vue'), props: true },
      { path: '/plan', component: () => import('@iq/core/screens/PlanScreen.vue') },
      { path: '/appearance', component: () => import('@iq/core/screens/AppearanceScreen.vue') },
      // AI tools (v0.6)
      { path: '/daily', component: () => import('@iq/core/screens/ai/PracticeHubScreen.vue') },
      { path: '/daily/drill', component: () => import('@iq/core/screens/ai/DrillScreen.vue') },
      { path: '/stories', component: () => import('@iq/core/screens/ai/StoryBankScreen.vue') },
      { path: '/onsite', component: () => import('@iq/core/screens/ai/OnsiteScreen.vue') },
      { path: '/onsite/:id', component: () => import('@iq/core/screens/ai/OnsiteScreen.vue'), props: true },
      { path: '/interpretation', component: () => import('@iq/core/screens/ai/InterpretationLabScreen.vue') },
      { path: '/cv-doctor', component: () => import('@iq/core/screens/ai/CvDoctorScreen.vue') },
      { path: '/self-intro', component: () => import('@iq/core/screens/ai/SelfIntroScreen.vue') },
      { path: '/sdlc', component: () => import('@iq/core/screens/ai/SdlcScreen.vue') },
      { path: '/sdlc/:id', component: () => import('@iq/core/screens/ai/SdlcScreen.vue'), props: true },
      { path: '/org', component: () => import('@iq/core/screens/ai/OrgScreen.vue') },
      { path: '/mentor-reviews/:id', component: () => import('@iq/core/screens/ai/MentorReviewScreen.vue'), props: true },
      { path: '/:pathMatch(.*)*', redirect: '/' },
    ],
  })
}
