<template>
  <view class="page">
    <ios-header title="我的" :scroll-top="scrollTop" />

    <!-- 个人卡片 -->
    <view class="profile card fade-up" hover-class="scale-pressed" @tap="go('/pages/profile/edit')">
      <image v-if="user?.avatar" :src="user.avatar" class="avatar" mode="aspectFill" />
      <view v-else class="avatar placeholder-avatar">{{ userStore.displayName.slice(0, 1) }}</view>
      <view class="flex1">
        <view class="name ellipsis">{{ userStore.displayName }}</view>
        <view class="muted small">{{ user?.phone || '点击完善资料，绑定手机号' }}</view>
      </view>
      <view class="level">
        <text class="crown">♛</text>{{ userStore.levelName }}
      </view>
      <view class="chevron" />
    </view>

    <!-- 订单快捷入口 -->
    <view class="group shortcuts">
      <view class="between sc-head" hover-class="cell-pressed" @tap="goOrders('all')">
        <text class="bold">我的订单</text>
        <view class="row muted small">全部订单<view class="chevron" /></view>
      </view>
      <view class="sc-grid">
        <view v-for="s in shortcuts" :key="s.label" class="sc-item" hover-class="pressed" @tap="goOrders(s.value)">
          <view class="sc-icon" :style="{ background: s.bg }">
            <text>{{ s.icon }}</text>
            <view v-if="count(s.value)" class="sc-badge">{{ count(s.value) }}</view>
          </view>
          <view class="sc-label">{{ s.label }}</view>
        </view>
      </view>
    </view>

    <view class="group">
      <view class="cell" hover-class="cell-pressed" @tap="go('/pages/address/list')">
        <view class="cell-icon" style="background: #ff9500">📍</view>
        <text class="cell-title">收货地址</text>
        <view class="chevron" />
      </view>
      <view class="cell" hover-class="cell-pressed" @tap="go('/pages/profile/edit')">
        <view class="cell-icon" style="background: #007aff">👤</view>
        <text class="cell-title">个人资料</text>
        <view class="chevron" />
      </view>
      <view class="cell">
        <view class="cell-icon" style="background: #af52de">💳</view>
        <text class="cell-title">结算方式</text>
        <text class="cell-value">{{ user?.monthly_credit ? '月结客户' : '现结' }}</text>
      </view>
    </view>

    <view class="section-title">物流与仓储</view>
    <view class="group">
      <view class="cell" hover-class="cell-pressed" @tap="scanAny">
        <view class="cell-icon" style="background: #34c759">⌗</view>
        <view class="flex1">
          <view class="cell-title">扫一扫</view>
          <view class="muted small">司机扫发货单接单 · 收货人扫签收码签字 · 仓管员扫库存码</view>
        </view>
        <view class="chevron" />
      </view>
      <view class="cell" hover-class="cell-pressed" @tap="go('/pages/driver/index')">
        <view class="cell-icon" style="background: #5856d6">🚚</view>
        <text class="cell-title">司机工作台</text>
        <text v-if="user?.is_driver" class="cell-value">{{ user.plate_no }}</text>
        <view class="chevron" />
      </view>
      <view class="cell" hover-class="cell-pressed" @tap="go('/pages/warehouse/index')">
        <view class="cell-icon" style="background: #a2845e">📦</view>
        <view class="flex1">
          <view class="cell-title">仓库扫码</view>
          <view class="muted small">仓管员扫码出入库 · 原料与成品库存预警</view>
        </view>
        <view class="chevron" />
      </view>
    </view>

    <view class="group">
      <view class="cell" hover-class="cell-pressed" @tap="call(SERVICE_PHONE)">
        <view class="cell-icon" style="background: #34c759">✆</view>
        <text class="cell-title">服务热线</text>
        <text class="cell-value">{{ SERVICE_PHONE }}</text>
        <view class="chevron" />
      </view>
      <view class="cell" hover-class="cell-pressed" @tap="call(SERVICE_TEL)">
        <view class="cell-icon" style="background: #007aff">☎</view>
        <text class="cell-title">座机电话</text>
        <text class="cell-value">{{ SERVICE_TEL }}</text>
        <view class="chevron" />
      </view>
    </view>

    <!-- 开发调试：单人即可走通运输流程 -->
    <block v-if="userStore.config.debug">
      <view class="section-title">开发调试</view>
      <view class="group">
        <view class="cell" hover-class="cell-pressed" @tap="devShip">
          <view class="cell-icon" style="background: #8e8e93">⚙︎</view>
          <view class="flex1">
            <view class="cell-title">把我已付款的订单生成发货单</view>
            <view class="muted small">模拟后台发货，然后以司机身份进入运输流程</view>
          </view>
          <view class="chevron" />
        </view>
      </view>
    </block>

    <view class="version muted small">
      <image class="brand-logo" src="/static/logo.png" mode="widthFix" />
      <view>{{ COMPANY_NAME }}</view>
      <view>馒小皖 v1.0.0</view>
    </view>
  </view>
</template>

<script setup>
import { computed, ref } from 'vue'
import { onPageScroll, onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import { post } from '@/api/request'
import { COMPANY_NAME, SERVICE_PHONE, SERVICE_TEL } from '@/config'
import { useUserStore } from '@/store/user'
import { call, confirm } from '@/utils'
import { scanAny } from '@/utils/scan'

const userStore = useUserStore()
const user = computed(() => userStore.user)
const scrollTop = ref(0)

const shortcuts = [
  { label: '待支付', value: 'pending_pay', icon: '💰', bg: 'rgba(255,59,48,0.1)' },
  { label: '生产中', value: 'pending_produce,producing,pending_ship', icon: '🥟', bg: 'rgba(255,149,0,0.12)' },
  { label: '配送中', value: 'shipping', icon: '🚚', bg: 'rgba(0,122,255,0.1)' },
  { label: '已完成', value: 'completed', icon: '✅', bg: 'rgba(52,199,89,0.12)' },
]

function count(value) {
  const c = user.value?.order_counts || {}
  return value.split(',').reduce((s, k) => s + (c[k] || 0), 0)
}

onShow(() => userStore.refresh().catch(() => {}))
onPageScroll((e) => (scrollTop.value = e.scrollTop))
onPullDownRefresh(async () => {
  await userStore.refresh().catch(() => {})
  uni.stopPullDownRefresh()
})

function go(url) {
  uni.navigateTo({ url })
}

function goOrders(value) {
  uni.setStorageSync('order_tab', value)
  uni.switchTab({ url: '/pages/order/list' })
}

async function devShip() {
  const r = await post('/api/dev/ship-my-orders')
  const ok = await confirm(`已生成发货单（${r.order_count} 个订单）。现在以司机身份扫码接单？`, { confirmText: '去接单' })
  if (ok) uni.navigateTo({ url: `/pages/driver/entry?t=${r.token}` })
}
</script>

<style lang="scss" scoped>
.profile {
  display: flex;
  align-items: center;
  margin-bottom: 32rpx;
  transition: transform 0.15s;
}

.avatar {
  width: 120rpx;
  height: 120rpx;
  margin-right: 28rpx;
  border-radius: 50%;
  flex-shrink: 0;
}

.placeholder-avatar {
  background: linear-gradient(135deg, #ffcc80, #ff9500);
  color: #fff;
  font-size: 48rpx;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
}

.name {
  font-size: 40rpx;
  font-weight: 700;
  margin-bottom: 6rpx;
}

.level {
  padding: 8rpx 18rpx;
  border-radius: 24rpx;
  background: linear-gradient(135deg, #2c2c2e, #48484a);
  color: #ffd99a;
  font-size: 22rpx;
  font-weight: 600;
  flex-shrink: 0;
}

.crown {
  margin-right: 4rpx;
}

.shortcuts {
  padding-bottom: 12rpx;
}

.sc-head {
  padding: 28rpx 32rpx 8rpx;
}

.sc-grid {
  display: flex;
  padding: 16rpx 8rpx;
}

.sc-item {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.sc-icon {
  position: relative;
  width: 92rpx;
  height: 92rpx;
  border-radius: 28rpx;
  font-size: 44rpx;
  display: flex;
  align-items: center;
  justify-content: center;
}

.sc-badge {
  position: absolute;
  top: -10rpx;
  right: -12rpx;
  min-width: 36rpx;
  height: 36rpx;
  padding: 0 8rpx;
  border-radius: 18rpx;
  border: 3rpx solid #fff;
  background: $red;
  color: #fff;
  font-size: 20rpx;
  font-weight: 600;
  line-height: 30rpx;
  text-align: center;
}

.sc-label {
  margin-top: 14rpx;
  font-size: 24rpx;
}

.version {
  text-align: center;
  padding: 8rpx 0 24rpx;
  line-height: 1.6;
}

.brand-logo {
  width: 120rpx;
  margin-bottom: 8rpx;
  opacity: 0.9;
}
</style>
