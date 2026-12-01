import { defineStore } from 'pinia'
import { get, login, put } from '@/api/request'

export const useUserStore = defineStore('user', {
  state: () => ({
    user: null,
    config: { debug: false, wx_enabled: false, wxpay_enabled: false },
  }),
  getters: {
    levelName: (s) => s.user?.level_name || '普通',
    displayName: (s) => s.user?.company || s.user?.contact_name || s.user?.nickname || '微信用户',
  },
  actions: {
    async init() {
      await login()
      const [config] = await Promise.all([get('/api/config', null, { silent: true }), this.refresh()])
      this.config = config
    },
    async refresh() {
      this.user = await get('/api/me', null, { silent: true })
      return this.user
    },
    async update(data) {
      this.user = { ...this.user, ...(await put('/api/me', data)) }
    },
  },
})
