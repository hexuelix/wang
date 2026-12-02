<template>
  <view class="home">
    <ios-header title="馒小皖" :subtitle="today" logo="/static/logo.png">
      <template #right>
        <view class="level-chip" hover-class="pressed" @tap="goMine">
          <text class="crown">♛</text>{{ userStore.levelName }}会员
        </view>
      </template>
    </ios-header>

    <view class="search-wrap">
      <view class="search">
        <view class="magnifier" />
        <input
          v-model="keyword"
          class="search-input"
          placeholder="搜索馒头、包子、花卷"
          placeholder-class="placeholder"
          confirm-type="search"
          @input="onSearch"
        />
        <view v-if="keyword" class="search-clear" @tap="clearSearch">×</view>
      </view>
    </view>

    <view class="body">
      <!-- 分类 -->
      <scroll-view v-if="!keyword" class="sidebar" scroll-y :show-scrollbar="false">
        <view
          v-for="c in sections"
          :key="c.id"
          class="side-item"
          :class="{ active: activeId === c.id }"
          @tap="selectCategory(c.id)"
        >
          {{ c.name }}
        </view>
        <view class="side-bottom" />
      </scroll-view>

      <!-- 商品 -->
      <scroll-view
        class="list"
        scroll-y
        :scroll-into-view="intoView"
        :scroll-with-animation="true"
        :show-scrollbar="false"
        @scroll="onListScroll"
      >
        <view v-if="loading" class="skeleton">
          <view v-for="i in 5" :key="i" class="sk-row">
            <view class="sk-thumb" />
            <view class="flex1"><view class="sk-line" /><view class="sk-line short" /></view>
          </view>
        </view>

        <block v-for="sec in visibleSections" :key="sec.id">
          <view :id="'sec-' + sec.id" class="sec">
            <view class="sec-title">{{ sec.name }}</view>
            <view
              v-for="(p, i) in sec.products"
              :key="p.id"
              class="product fade-up"
              :style="{ animationDelay: i * 40 + 'ms' }"
              hover-class="cell-pressed"
              :hover-stay-time="60"
              @tap="openProduct(p)"
            >
              <product-thumb :src="p.image" :name="p.name" :size="148" />
              <view class="p-info">
                <view class="p-name ellipsis">{{ p.name }}</view>
                <view class="p-spec">
                  {{ p.spec }}
                  <text v-if="p.stock_status !== 'normal'" class="tag" :class="p.stock_status === 'out' ? 'red' : 'tint'">
                    {{ p.stock_text }}
                  </text>
                </view>
                <view v-if="p.min_qty > 1" class="p-min">{{ p.min_qty }}{{ p.unit }}起订</view>
                <view class="p-bottom">
                  <view class="price">
                    <text class="yen">¥</text>{{ money(p.price) }}
                    <text class="p-unit">/{{ p.unit }}</text>
                    <text v-if="p.price < p.std_price" class="p-std">¥{{ money(p.std_price) }}</text>
                  </view>
                  <ios-stepper
                    v-if="p.stock_status !== 'out'"
                    :model-value="cart.qtyMap[p.id] || 0"
                    :min="p.min_qty"
                    @change="(v) => cart.setQty(p.id, v)"
                  />
                </view>
              </view>
            </view>
          </view>
        </block>

        <view v-if="!loading && keyword && !visibleSections.length" class="empty">
          <view class="empty-icon">🔍</view>
          <view class="empty-title">没有找到相关商品</view>
          <view class="small">换个关键词试试</view>
        </view>
        <view class="list-bottom" />
      </scroll-view>
    </view>

    <!-- 悬浮购物车 -->
    <view class="cart-bar" :class="{ show: cart.count > 0 }">
      <view class="cart-left" @tap="goCart">
        <view class="cart-icon">
          <text>🛍</text>
          <view class="badge">{{ cart.count > 99 ? '99+' : cart.count }}</view>
        </view>
        <view>
          <view class="cart-total"><text class="yen">¥</text>{{ money(cart.total) }}</view>
          <view class="cart-tip">{{ deliveryTip }}</view>
        </view>
      </view>
      <view class="cart-btn" hover-class="pressed" @tap="checkout">去结算</view>
    </view>

    <phone-bind v-model:show="askPhone" title="授权手机号" desc="享受会员价、接收配送和订单通知" @skip="skipPhone" />
  </view>
</template>

<script setup>
import { computed, getCurrentInstance, nextTick, ref, watch } from 'vue'
import { onLoad, onShow, onShareAppMessage } from '@dcloudio/uni-app'
import { get } from '@/api/request'
import { useCartStore } from '@/store/cart'
import { useUserStore } from '@/store/user'
import { money } from '@/utils'

const cart = useCartStore()
const userStore = useUserStore()
const instance = getCurrentInstance()

const categories = ref([])
const products = ref([])
const loading = ref(true)
const keyword = ref('')
const activeId = ref(0)
const intoView = ref('')
const deliveryTip = '今日 20:00 前下单，次日早上送达'
let offsets = []
let lockScrollSync = false
let searchTimer = null

const week = ['日', '一', '二', '三', '四', '五', '六']
const d = new Date()
const today = `${d.getMonth() + 1}月${d.getDate()}日 星期${week[d.getDay()]}`

const sections = computed(() =>
  categories.value
    .map((c) => ({ ...c, products: products.value.filter((p) => p.category_id === c.id) }))
    .filter((c) => c.products.length),
)

const visibleSections = computed(() => {
  if (!keyword.value) return sections.value
  const k = keyword.value.trim()
  const hits = products.value.filter((p) => p.name.includes(k) || p.spec.includes(k))
  return hits.length ? [{ id: 'search', name: `搜索结果 · ${hits.length}`, products: hits }] : []
})

async function load() {
  const [cats, prods] = await Promise.all([get('/api/categories'), get('/api/products')])
  categories.value = cats
  products.value = prods
  loading.value = false
  if (!activeId.value && sections.value.length) activeId.value = sections.value[0].id
  await nextTick()
  measure()
}

// 记录每个分类区块的位置，用于右侧滚动时联动左侧分类
function measure() {
  setTimeout(() => {
    uni
      .createSelectorQuery()
      .in(instance.proxy)
      .selectAll('.sec')
      .boundingClientRect()
      .select('.list')
      .boundingClientRect()
      .exec(([secs, list]) => {
        if (!secs || !list) return
        offsets = secs.map((r, i) => ({ id: sections.value[i]?.id, top: r.top - list.top }))
      })
  }, 300)
}

function selectCategory(id) {
  activeId.value = id
  lockScrollSync = true
  intoView.value = ''
  nextTick(() => (intoView.value = 'sec-' + id))
  setTimeout(() => (lockScrollSync = false), 500)
}

function onListScroll(e) {
  if (lockScrollSync || keyword.value || !offsets.length) return
  const top = e.detail.scrollTop + 10
  let current = offsets[0].id
  for (const o of offsets) if (o.top <= top) current = o.id
  activeId.value = current
}

function onSearch() {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    if (!keyword.value) nextTick(measure)
  }, 200)
}

function clearSearch() {
  keyword.value = ''
  nextTick(measure)
}

function openProduct(p) {
  uni.navigateTo({ url: `/pages/product/detail?id=${p.id}` })
}

function goCart() {
  uni.switchTab({ url: '/pages/cart/cart' })
}

function goMine() {
  uni.switchTab({ url: '/pages/mine/mine' })
}

function checkout() {
  uni.navigateTo({ url: '/pages/order/confirm?from=cart' })
}

// 首次进入提示授权手机号；跳过后 7 天内不再提示（下单时仍需绑定）
const PHONE_SKIP_KEY = 'phone_prompt_skipped_at'
const askPhone = ref(false)
let phoneAsked = false
watch(
  () => userStore.user,
  (u) => {
    if (!u || u.phone || phoneAsked) return
    phoneAsked = true
    if (Date.now() - (uni.getStorageSync(PHONE_SKIP_KEY) || 0) > 7 * 86400000) askPhone.value = true
  },
  { immediate: true },
)
function skipPhone() {
  uni.setStorageSync(PHONE_SKIP_KEY, Date.now())
}

onLoad(load)
onShow(() => {
  cart.refresh().catch(() => {})
  // 会员等级变化后价格需要刷新
  if (!loading.value) get('/api/products', null, { silent: true }).then((r) => (products.value = r))
})
onShareAppMessage(() => ({ title: '馒小皖 · 新鲜馒头包子，在线订货', path: '/pages/index/index' }))
</script>

<style lang="scss" scoped>
.home {
  height: calc(100vh - var(--window-bottom, 0px));
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.level-chip {
  display: flex;
  align-items: center;
  height: 56rpx;
  padding: 0 22rpx;
  margin-bottom: 12rpx;
  border-radius: 28rpx;
  background: linear-gradient(135deg, #2c2c2e, #48484a);
  color: #ffd99a;
  font-size: 24rpx;
  font-weight: 600;
}

.crown {
  margin-right: 6rpx;
}

.search-wrap {
  padding: 0 32rpx 20rpx;
}

.search {
  display: flex;
  align-items: center;
  height: 72rpx;
  padding: 0 20rpx;
  border-radius: 20rpx;
  background: $fill;
}

.magnifier {
  position: relative;
  width: 24rpx;
  height: 24rpx;
  margin-right: 14rpx;
  border: 4rpx solid rgba(60, 60, 67, 0.6);
  border-radius: 50%;
  flex-shrink: 0;
}

.magnifier::after {
  content: '';
  position: absolute;
  width: 4rpx;
  height: 12rpx;
  right: -8rpx;
  bottom: -10rpx;
  background: rgba(60, 60, 67, 0.6);
  border-radius: 2rpx;
  transform: rotate(-45deg);
}

.search-input {
  flex: 1;
  font-size: 32rpx;
}

.search-clear {
  width: 36rpx;
  height: 36rpx;
  line-height: 32rpx;
  text-align: center;
  border-radius: 50%;
  background: rgba(60, 60, 67, 0.3);
  color: #fff;
  font-size: 30rpx;
}

.body {
  flex: 1;
  display: flex;
  min-height: 0;
}

.sidebar {
  width: 180rpx;
  height: 100%;
  flex-shrink: 0;
}

.side-item {
  position: relative;
  height: 100rpx;
  line-height: 100rpx;
  text-align: center;
  font-size: 28rpx;
  color: $label-2;
  transition: all 0.25s $ease;
}

.side-item.active {
  background: #fff;
  color: $label;
  font-weight: 600;
  border-radius: 0 24rpx 24rpx 0;
}

.side-item.active::before {
  content: '';
  position: absolute;
  left: 0;
  top: 32rpx;
  bottom: 32rpx;
  width: 8rpx;
  border-radius: 0 6rpx 6rpx 0;
  background: $tint;
}

.side-bottom,
.list-bottom {
  height: 200rpx;
}

.list {
  flex: 1;
  height: 100%;
  background: #fff;
  border-radius: 32rpx 0 0 0;
}

.sec-title {
  padding: 28rpx 28rpx 8rpx;
  font-size: 26rpx;
  font-weight: 600;
  color: $label-2;
}

.product {
  display: flex;
  padding: 20rpx 28rpx 20rpx 24rpx;
  border-radius: 24rpx;
  margin: 0 8rpx;
}

.p-info {
  flex: 1;
  min-width: 0;
  margin-left: 22rpx;
  display: flex;
  flex-direction: column;
}

.p-name {
  font-size: 30rpx;
  font-weight: 600;
}

.p-spec {
  margin-top: 6rpx;
  font-size: 24rpx;
  color: $label-2;
  display: flex;
  align-items: center;
  gap: 10rpx;
}

.p-min {
  margin-top: 4rpx;
  font-size: 22rpx;
  color: $tint;
}

.p-bottom {
  margin-top: auto;
  padding-top: 12rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.price {
  font-size: 34rpx;
}

.p-unit {
  font-size: 22rpx;
  color: $label-2;
  font-weight: 400;
}

.p-std {
  margin-left: 8rpx;
  font-size: 22rpx;
  color: $label-3;
  font-weight: 400;
  text-decoration: line-through;
}

/* 骨架屏 */
.skeleton {
  padding: 24rpx;
}

.sk-row {
  display: flex;
  margin-bottom: 32rpx;
}

.sk-thumb {
  width: 148rpx;
  height: 148rpx;
  border-radius: 24rpx;
  margin-right: 22rpx;
}

.sk-line {
  height: 30rpx;
  margin: 12rpx 0 20rpx;
  border-radius: 8rpx;
  width: 80%;
}

.sk-line.short {
  width: 45%;
}

.sk-thumb,
.sk-line {
  background: linear-gradient(90deg, #f2f2f7 25%, #e5e5ea 37%, #f2f2f7 63%);
  background-size: 400% 100%;
  animation: shimmer 1.4s ease infinite;
}

@keyframes shimmer {
  0% { background-position: 100% 50%; }
  100% { background-position: 0 50%; }
}

/* 悬浮购物车 */
.cart-bar {
  position: fixed;
  left: 24rpx;
  right: 24rpx;
  bottom: calc(var(--window-bottom, 0px) + 20rpx);
  z-index: 60;
  height: 112rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 12rpx 0 24rpx;
  border-radius: 56rpx;
  background: rgba(28, 28, 30, 0.9);
  backdrop-filter: saturate(180%) blur(40rpx);
  -webkit-backdrop-filter: saturate(180%) blur(40rpx);
  box-shadow: 0 16rpx 48rpx rgba(0, 0, 0, 0.22);
  transform: translateY(200rpx);
  opacity: 0;
  transition: all 0.45s $ease;
  pointer-events: none;
}

.cart-bar.show {
  transform: none;
  opacity: 1;
  pointer-events: auto;
}

.cart-left {
  display: flex;
  align-items: center;
  flex: 1;
}

.cart-icon {
  position: relative;
  width: 80rpx;
  height: 80rpx;
  margin-right: 20rpx;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.12);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 40rpx;
}

.badge {
  position: absolute;
  top: -6rpx;
  right: -10rpx;
  min-width: 36rpx;
  height: 36rpx;
  padding: 0 8rpx;
  border-radius: 18rpx;
  background: $red;
  color: #fff;
  font-size: 22rpx;
  font-weight: 600;
  line-height: 36rpx;
  text-align: center;
}

.cart-total {
  color: #fff;
  font-size: 36rpx;
  font-weight: 700;
}

.cart-total .yen {
  font-size: 24rpx;
}

.cart-tip {
  color: rgba(235, 235, 245, 0.6);
  font-size: 20rpx;
}

.cart-btn {
  height: 88rpx;
  line-height: 88rpx;
  padding: 0 44rpx;
  border-radius: 44rpx;
  background: $tint;
  color: #fff;
  font-size: 30rpx;
  font-weight: 600;
}
</style>
