import { defineStore } from 'pinia'
import { del, get, post } from '@/api/request'

const TAB_INDEX = 1

export const useCartStore = defineStore('cart', {
  state: () => ({ items: [], total: 0, count: 0 }),
  getters: {
    qtyMap: (s) => Object.fromEntries(s.items.map((i) => [i.product.id, i.qty])),
  },
  actions: {
    apply(data) {
      this.items = data.items
      this.total = data.total
      this.count = data.count
      this.syncBadge()
    },
    syncBadge() {
      // 非 tabBar 页面调用会失败，忽略即可
      const opt = { index: TAB_INDEX, fail: () => {} }
      if (this.count > 0) uni.setTabBarBadge({ ...opt, text: this.count > 99 ? '99+' : String(this.count) })
      else uni.removeTabBarBadge(opt)
    },
    async refresh() {
      this.apply(await get('/api/cart', null, { silent: true }))
    },
    async setQty(productId, qty) {
      // 乐观更新，让步进器响应更跟手
      const item = this.items.find((i) => i.product.id === productId)
      if (item) item.qty = qty
      this.apply(await post('/api/cart/set', { product_id: productId, qty: Math.max(qty, 0) }))
    },
    async clear() {
      this.apply(await del('/api/cart'))
    },
  },
})
