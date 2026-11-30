// Auth session. Dev: /auth/dev-token. Prod: replace `login` with your IdP (OIDC PKCE) and
// keep the rest — the API client only needs a bearer token.
import { defineStore } from 'pinia'
import { api, setToken, setUnauthorizedHandler } from '@iq/core/api/client'
import { platform } from '@iq/core/platform'

const KEY = 'iq.session'

export const useSessionStore = defineStore('session', {
  state: () => ({ token: null as string | null, userId: null as string | null, restored: false }),
  getters: { isAuthenticated: (s) => !!s.token },
  actions: {
    async restore() {
      if (this.restored) return
      const raw = await platform().storage.get(KEY)
      if (raw) {
        try {
          const { token, userId } = JSON.parse(raw)
          if (!isExpired(token)) { this.token = token; this.userId = userId; setToken(token) }
        } catch { /* corrupted → logged out */ }
      }
      setUnauthorizedHandler(() => void this.logout())
      this.restored = true
    },
    async login(userId: string) {
      const { access_token } = await api.devToken(userId.trim())
      this.token = access_token
      this.userId = userId.trim()
      setToken(access_token)
      await platform().storage.set(KEY, JSON.stringify({ token: access_token, userId: this.userId }))
    },
    async logout() {
      this.token = null
      this.userId = null
      setToken(null)
      await platform().storage.remove(KEY)
    },
  },
})

function isExpired(jwt: string): boolean {
  try {
    const payload = JSON.parse(atob(jwt.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')))
    return typeof payload.exp === 'number' && payload.exp * 1000 < Date.now() + 60_000
  } catch { return true }
}
