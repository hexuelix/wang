<template>
  <view v-if="p" class="page has-bar">
    <view class="hero">
      <product-thumb :src="p.image" :name="p.name" :size="560" :radius="48" />
    </view>

    <view class="card info">
      <view class="name">{{ p.name }}</view>
      <view class="spec">
        {{ p.spec }}
        <text v-if="p.stock_status !== 'normal'" class="tag" :class="p.stock_status === 'out' ? 'red' : 'tint'">
          {{ p.stock_text }}
        </text>
      </view>
      <view class="price-row">
        <view class="price big"><text class="yen">¥</text>{{ money(p.price) }}<text class="unit">/{{ p.unit }}</text></view>
        <view v-if="p.price < p.std_price" class="member-tag">
          {{ userStore.levelName }}会员价 · 省 ¥{{ money(p.std_price - p.price) }}
        </view>
      </view>
      <view v-if="p.price < p.std_price" class="std">标准价 ¥{{ money(p.std_price) }}</view>
    </view>

    <view class="section-title">商品介绍</view>
    <view class="group">
      <view class="cell desc">{{ p.description || '暂无介绍' }}</view>
    </view>

    <view class="section-title">购买须知</view>
    <view class="group">
      <view class="cell"><text class="cell-title">起订量</text><text class="cell-value">{{ p.min_qty }}{{ p.unit }}</text></view>
      <view class="cell"><text class="cell-title">配送</text><text class="cell-value">自有车辆 / 物流配送</text></view>
      <view class="cell"><text class="cell-title">保存方式</text><text class="cell-value">冷藏或冷冻保存</text></view>
    </view>

    <view class="bottom-bar">
      <view class="cart-entry" hover-class="pressed" @tap="goCart">
        <text class="cart-emoji">🛍</text>
        <view v-if="cart.count" class="badge">{{ cart.count }}</view>
      </view>
      <view class="flex1 qty-box">
        <text class="muted small">数量</text>
        <ios-stepper
          :model-value="qty"
          :min="p.min_qty"
          @change="(v) => cart.setQty(p.id, v)"
        />
      </view>
      <view
        class="btn"
        :class="{ disabled: p.stock_status === 'out' }"
        hover-class="scale-pressed"
        @tap="buyNow"
      >
        立即下单
      </view>
    </view>
  </view>
</template>

<script setup>
import { computed, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { get } from '@/api/request'
import { useCartStore } from '@/store/cart'
import { useUserStore } from '@/store/user'
import { money } from '@/utils'

const cart = useCartStore()
const userStore = useUserStore()
const p = ref(null)
const qty = computed(() => (p.value ? cart.qtyMap[p.value.id] || 0 : 0))

onLoad(async ({ id }) => {
  p.value = await get(`/api/products/${id}`)
  uni.setNavigationBarTitle({ title: p.value.name })
})

function goCart() {
  uni.switchTab({ url: '/pages/cart/cart' })
}

async function buyNow() {
  if (p.value.stock_status === 'out') return
  if (!qty.value) await cart.setQty(p.value.id, p.value.min_qty)
  uni.navigateTo({ url: '/pages/order/confirm?from=cart' })
}
</script>

<style lang="scss" scoped>
.hero {
  display: flex;
  justify-content: center;
  padding: 24rpx 0 40rpx;
}

.info {
  margin-bottom: 48rpx;
}

.name {
  font-size: 44rpx;
  font-weight: 700;
}

.spec {
  margin-top: 8rpx;
  color: $label-2;
  display: flex;
  gap: 12rpx;
  align-items: center;
}

.price-row {
  margin-top: 24rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.price.big {
  font-size: 52rpx;
  color: $tint;
}

.unit {
  font-size: 26rpx;
  font-weight: 400;
  color: $label-2;
}

.member-tag {
  padding: 8rpx 18rpx;
  border-radius: 12rpx;
  background: linear-gradient(135deg, #2c2c2e, #48484a);
  color: #ffd99a;
  font-size: 22rpx;
  font-weight: 600;
}

.std {
  margin-top: 6rpx;
  font-size: 24rpx;
  color: $label-3;
  text-decoration: line-through;
}

.desc {
  line-height: 1.7;
  color: $label;
}

.cart-entry {
  position: relative;
  width: 88rpx;
  height: 88rpx;
  border-radius: 24rpx;
  background: $fill;
  display: flex;
  align-items: center;
  justify-content: center;
}

.cart-emoji {
  font-size: 40rpx;
}

.badge {
  position: absolute;
  top: -8rpx;
  right: -8rpx;
  min-width: 34rpx;
  height: 34rpx;
  padding: 0 8rpx;
  border-radius: 17rpx;
  background: $red;
  color: #fff;
  font-size: 20rpx;
  line-height: 34rpx;
  text-align: center;
}

.qty-box {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 8rpx;
}
</style>
