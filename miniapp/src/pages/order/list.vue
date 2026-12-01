<template>
  <view class="page">
    <ios-header title="订单" :scroll-top="scrollTop" />

    <view class="seg-wrap" :class="{ stuck: scrollTop > 36 }" :style="{ top: stickyTop + 'px' }">
      <ios-segmented v-model="status" :items="ORDER_TABS" @change="reload" />
    </view>

    <view class="list">
      <view
        v-for="(o, i) in orders"
        :key="o.id"
        class="order card fade-up"
        :style="{ animationDelay: (i % 10) * 40 + 'ms' }"
        hover-class="scale-pressed"
        :hover-stay-time="60"
        @tap="open(o)"
      >
        <view class="between head">
          <text class="muted small">{{ o.created_at }}</text>
          <text class="tag" :class="STATUS_COLOR[o.status]">{{ o.status_text }}</text>
        </view>
        <view class="thumbs">
          <view v-for="it in o.items.slice(0, 4)" :key="it.product_id" class="thumb-item">
            <product-thumb :src="it.image" :name="it.name" :size="112" :radius="20" />
            <view class="thumb-name ellipsis">{{ it.name }}</view>
          </view>
          <view v-if="o.items.length > 4" class="more">+{{ o.items.length - 4 }}</view>
        </view>
        <view class="between foot">
          <text class="muted small">共 {{ o.item_count }} 件 · {{ o.pay_method_text }}</text>
          <view class="price">
            <text class="yen">¥</text>{{ money(o.total_amount) }}
          </view>
        </view>
        <view v-if="actions(o).length" class="actions">
          <view
            v-for="a in actions(o)"
            :key="a.key"
            class="btn small"
            :class="a.style"
            hover-class="pressed"
            @tap.stop="act(a.key, o)"
          >
            {{ a.label }}
          </view>
        </view>
      </view>
    </view>

    <view v-if="loaded && !orders.length" class="empty">
      <view class="empty-icon">📦</view>
      <view class="empty-title">暂无订单</view>
      <view class="small">下单后可以在这里查看进度和物流</view>
    </view>
    <view v-if="orders.length && noMore" class="end muted small">没有更多了</view>
  </view>
</template>

<script setup>
import { ref } from 'vue'
import { onPageScroll, onPullDownRefresh, onReachBottom, onShow } from '@dcloudio/uni-app'
import { get, post } from '@/api/request'
import { ORDER_TABS, STATUS_COLOR, money, toast } from '@/utils'
import { payOrder } from '@/utils/pay'

const status = ref('')
const orders = ref([])
const loaded = ref(false)
const noMore = ref(false)
const scrollTop = ref(0)
let page = 1

const win = uni.getWindowInfo()
let stickyTop = (win.statusBarHeight || 20) + 44
// #ifdef MP
const menu = uni.getMenuButtonBoundingClientRect()
if (menu && menu.top) stickyTop = menu.bottom + (menu.top - win.statusBarHeight)
// #endif

async function load(reset = false) {
  if (reset) {
    page = 1
    noMore.value = false
  }
  const rows = await get('/api/orders', { status: status.value, page, size: 10 })
  orders.value = reset ? rows : orders.value.concat(rows)
  noMore.value = rows.length < 10
  loaded.value = true
}

function reload() {
  uni.pageScrollTo({ scrollTop: 0, duration: 0 })
  load(true)
}

// 「我的」页面点击订单分类时会通过 storage 带过来筛选条件
onShow(() => {
  const preset = uni.getStorageSync('order_tab')
  if (preset) {
    uni.removeStorageSync('order_tab')
    status.value = preset === 'all' ? '' : preset
  }
  load(true)
})
onPullDownRefresh(async () => {
  await load(true).catch(() => {})
  uni.stopPullDownRefresh()
})
onReachBottom(() => {
  if (noMore.value) return
  page++
  load()
})
onPageScroll((e) => (scrollTop.value = e.scrollTop))

function actions(o) {
  const list = []
  if (o.status === 'pending_pay' && o.pay_status === 'unpaid') {
    list.push({ key: 'pay', label: '去支付', style: '' })
  }
  if (o.status === 'shipping') list.push({ key: 'track', label: '查看物流', style: 'secondary' })
  if (['completed', 'cancelled'].includes(o.status)) list.push({ key: 'reorder', label: '再来一单', style: 'secondary' })
  return list
}

async function act(key, o) {
  if (key === 'pay') {
    if (o.pay_method === 'transfer') return uni.navigateTo({ url: `/pages/order/transfer?id=${o.id}` })
    if (await payOrder(o.id)) load(true)
  } else if (key === 'track') {
    open(o)
  } else if (key === 'reorder') {
    const r = await post(`/api/orders/${o.id}/reorder`)
    toast(r.skipped ? `已加入购物车，${r.skipped} 件商品已下架` : '已加入购物车')
    setTimeout(() => uni.switchTab({ url: '/pages/cart/cart' }), 600)
  }
}

function open(o) {
  uni.navigateTo({ url: `/pages/order/detail?id=${o.id}` })
}
</script>

<style lang="scss" scoped>
.seg-wrap {
  position: sticky;
  z-index: 90;
  padding: 0 32rpx 24rpx;
  transition: background 0.25s;
}

.seg-wrap.stuck {
  background: rgba(249, 249, 249, 0.86);
  backdrop-filter: saturate(180%) blur(40rpx);
  -webkit-backdrop-filter: saturate(180%) blur(40rpx);
  padding-top: 12rpx;
}

.order {
  transition: transform 0.15s, opacity 0.15s;
}

.head {
  margin-bottom: 24rpx;
}

.thumbs {
  display: flex;
  align-items: flex-start;
  gap: 20rpx;
}

.thumb-item {
  width: 112rpx;
}

.thumb-name {
  margin-top: 8rpx;
  font-size: 22rpx;
  color: $label-2;
  text-align: center;
}

.more {
  width: 112rpx;
  height: 112rpx;
  border-radius: 20rpx;
  background: $fill;
  color: $label-2;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 600;
}

.foot {
  margin-top: 24rpx;
}

.foot .price {
  font-size: 36rpx;
}

.actions {
  margin-top: 24rpx;
  display: flex;
  justify-content: flex-end;
  gap: 16rpx;
}

.end {
  text-align: center;
  padding: 24rpx 0;
}
</style>
