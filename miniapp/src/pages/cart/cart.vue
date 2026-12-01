<template>
  <view class="page" :class="{ 'has-bar': cart.items.length }">
    <ios-header title="购物车" :scroll-top="scrollTop">
      <template #right>
        <view v-if="cart.items.length" class="edit-btn" hover-class="pressed" @tap="clearAll">清空</view>
      </template>
    </ios-header>

    <view v-if="cart.items.length" class="group">
      <view
        v-for="(item, i) in cart.items"
        :key="item.id"
        class="cell item fade-up"
        :class="{ off: !item.available }"
        :style="{ animationDelay: i * 40 + 'ms' }"
      >
        <product-thumb :src="item.product.image" :name="item.product.name" :size="132" />
        <view class="flex1 info">
          <view class="name ellipsis">{{ item.product.name }}</view>
          <view class="muted small">{{ item.product.spec }}</view>
          <view class="bottom">
            <view class="price"><text class="yen">¥</text>{{ money(item.product.price) }}</view>
            <text v-if="!item.available" class="tag red">已下架</text>
            <ios-stepper
              v-else
              :model-value="item.qty"
              :min="item.product.min_qty"
              @change="(v) => onQty(item, v)"
            />
          </view>
        </view>
      </view>
    </view>

    <view v-if="cart.items.length" class="section-footer tip">价格已按您的{{ userStore.levelName }}会员等级计算，下单时锁定价格</view>

    <view v-if="!cart.items.length" class="empty">
      <view class="empty-icon">🧺</view>
      <view class="empty-title">购物车还是空的</view>
      <view class="small">去挑选新鲜出炉的馒头包子吧</view>
      <view class="btn small go" hover-class="scale-pressed" @tap="goShop">去订货</view>
    </view>

    <view v-if="cart.items.length" class="bottom-bar tabbar-safe">
      <view class="flex1">
        <view class="muted small">合计 {{ cart.count }} 件</view>
        <view class="price total"><text class="yen">¥</text>{{ money(cart.total) }}</view>
      </view>
      <view class="btn" :class="{ disabled: !cart.count }" hover-class="scale-pressed" @tap="checkout">去结算</view>
    </view>
  </view>
</template>

<script setup>
import { ref } from 'vue'
import { onPageScroll, onShow } from '@dcloudio/uni-app'
import { useCartStore } from '@/store/cart'
import { useUserStore } from '@/store/user'
import { confirm, money } from '@/utils'

const cart = useCartStore()
const userStore = useUserStore()
const scrollTop = ref(0)

onShow(() => cart.refresh().catch(() => {}))
onPageScroll((e) => (scrollTop.value = e.scrollTop))

async function onQty(item, v) {
  if (v === 0 && !(await confirm(`从购物车移除「${item.product.name}」？`, { confirmText: '移除', danger: true }))) {
    return
  }
  cart.setQty(item.product.id, v)
}

async function clearAll() {
  if (await confirm('确定清空购物车吗？', { confirmText: '清空', danger: true })) cart.clear()
}

function goShop() {
  uni.switchTab({ url: '/pages/index/index' })
}

function checkout() {
  if (cart.count) uni.navigateTo({ url: '/pages/order/confirm?from=cart' })
}
</script>

<style lang="scss" scoped>
.edit-btn {
  color: $tint;
  font-size: 32rpx;
  padding: 0 0 16rpx 20rpx;
}

.item {
  align-items: stretch;
  padding: 24rpx 32rpx;
}

.item.off {
  opacity: 0.5;
}

.info {
  margin-left: 24rpx;
  display: flex;
  flex-direction: column;
}

.name {
  font-size: 30rpx;
  font-weight: 600;
  margin-bottom: 4rpx;
}

.bottom {
  margin-top: auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.price {
  font-size: 32rpx;
}

.tip {
  margin-top: -32rpx;
}

.go {
  display: inline-flex;
  margin-top: 40rpx;
}

.total {
  font-size: 40rpx;
  color: $tint;
}

/* tab 页的底部已由 tabBar 处理安全区 */
.tabbar-safe {
  padding-bottom: 20rpx;
}
</style>
