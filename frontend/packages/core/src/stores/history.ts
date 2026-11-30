// Dashboard (/) and Results (/results/:id) read from here.
import { defineStore } from 'pinia'
import { api, pollUntil, type Evaluation, type Interview, type LearningPlan } from '@iq/core/api/client'

export const useHistoryStore = defineStore('history', {
  state: () => ({
    items: [] as Interview[],
    hasMore: true,
    loading: false,
    evaluations: {} as Record<string, Evaluation>,
    plans: {} as Record<string, LearningPlan>,
  }),
  actions: {
    async loadMore(limit = 20) {
      if (this.loading || !this.hasMore) return
      this.loading = true
      try {
        const cursor = this.items.at(-1)?.id // keyset pagination
        const page = await api.listInterviews(cursor, limit)
        this.items.push(...page)
        this.hasMore = page.length === limit
      } finally { this.loading = false }
    },
    async refresh() { this.items = []; this.hasMore = true; await this.loadMore() },

    /** Results screen: waits for async evaluation → learning plan. */
    async loadResults(id: string) {
      this.evaluations[id] = await pollUntil(() => api.getEvaluation(id))
      if (this.evaluations[id].status === 'done') {
        this.plans[id] = await pollUntil(() => api.getLearningPlan(id))
      }
    },
    async remove(id: string) {
      await api.deleteInterview(id)
      this.items = this.items.filter((i) => i.id !== id)
      delete this.evaluations[id]; delete this.plans[id]
    },
  },
})
