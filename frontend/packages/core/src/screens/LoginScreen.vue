<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useSessionStore } from '@iq/core/stores/session'
import AvatarImg from '@iq/core/components/AvatarImg.vue'
import type { InterviewerAppearance } from '@iq/core/avatar/spec'

const emit = defineEmits<{ done: [] }>()
const { t, tm, rt, locale } = useI18n()
const session = useSessionStore()
const ICONS = ['📄', '🎥', '📈']
const usp = computed(() => (tm('login.usp') as unknown as string[]).map((l) => rt(l)))
const userId = ref('')
const busy = ref(false)
const error = ref('')

const hero: InterviewerAppearance = {
  renderer: 'illustrated', background: 'modern_office', demeanor: 'warm',
  avatar: { skin_tone: 'fair', hair_style: 'bob', hair_color: 'dark_brown', facial_hair: 'none', eyewear: 'round', outfit: 'blazer', outfit_color: 'navy', accessory: 'none', age: 'adult' },
}

async function submit() {
  if (!userId.value.trim()) return
  busy.value = true
  error.value = ''
  try { await session.login(userId.value); emit('done') }
  catch (e: any) { error.value = e?.message ?? t('common.error') }
  finally { busy.value = false }
}
</script>

<template>
  <div class="iq login">
    <section class="login-hero">
      <div class="brand"><span class="logo">IQ</span> {{ t('app.name') }}</div>
      <h1>{{ t('app.tagline') }}</h1>
      <AvatarImg :look="hero" id="login-hero" class="hero-avatar" />
      <ul class="usp">
        <li v-for="(line, i) in usp" :key="i">{{ ICONS[i] }} {{ line }}</li>
      </ul>
    </section>
    <section class="login-form iq-card">
      <div class="lang">
        <button class="iq-btn iq-btn--ghost" :aria-pressed="locale === 'vi'" @click="locale = 'vi'">VI</button>
        <button class="iq-btn iq-btn--ghost" :aria-pressed="locale === 'en'" @click="locale = 'en'">EN</button>
      </div>
      <h2>{{ t('login.title') }}</h2>
      <form class="iq-stack" @submit.prevent="submit">
        <label class="iq-label">{{ t('login.userId') }}
          <input v-model="userId" class="iq-input" autocomplete="username" :placeholder="'tzung@example.com'" autofocus>
          <span class="iq-faint">{{ t('login.userIdHint') }}</span>
        </label>
        <button class="iq-btn iq-btn--primary iq-btn--lg iq-btn--block" :disabled="busy || !userId.trim()">{{ t('login.submit') }}</button>
        <p v-if="error" class="iq-error">{{ error }}</p>
      </form>
      <p class="iq-faint">{{ t('login.devNote') }}</p>
    </section>
  </div>
</template>

<style scoped>
.login { min-height: 100%; display: grid; grid-template-columns: 1.2fr 1fr; gap: 40px; align-items: center; padding: 48px max(24px, 6vw); background:
  radial-gradient(1200px 500px at 10% -10%, #E3E8FF 0%, transparent 60%), var(--iq-bg); }
.brand { display: flex; align-items: center; gap: 10px; font-weight: 750; font-size: 18px; }
.logo { width: 36px; height: 36px; border-radius: 10px; display: grid; place-items: center; background: var(--iq-primary); color: #fff; font-size: 14px; }
.login-hero { display: flex; flex-direction: column; gap: 20px; }
.login-hero h1 { font-size: clamp(24px, 3vw, 34px); max-width: 560px; }
.hero-avatar { max-width: 520px; box-shadow: var(--iq-shadow-lg); border-radius: 18px; }
.usp { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 8px; color: var(--iq-muted); }
.login-form { position: relative; display: flex; flex-direction: column; gap: 18px; max-width: 420px; width: 100%; justify-self: center; padding: 28px; }
.lang { position: absolute; top: 12px; right: 12px; display: flex; }
.lang button { min-height: 32px; padding: 0 10px; }
.lang button[aria-pressed="true"] { color: var(--iq-primary); }
@media (max-width: 860px) {
  .login { grid-template-columns: 1fr; padding: calc(24px + var(--iq-safe-top)) 20px 24px; gap: 24px; }
  .hero-avatar, .usp { display: none; }
  .login-form { max-width: none; }
}
</style>
