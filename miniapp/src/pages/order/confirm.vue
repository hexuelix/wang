<template>
  <view class="page has-bar">
    <!-- 收货地址 -->
    <view class="group address" hover-class="cell-pressed" @tap="chooseAddress">
      <view v-if="address" class="cell addr-cell">
        <view class="pin">📍</view>
        <view class="flex1">
          <view class="addr-main">{{ address.full }}</view>
          <view class="muted small">{{ address.name }}　{{ address.phone }}</view>
        </view>
        <view class="chevron" />
      </view>
      <view v-else class="cell addr-cell">
        <view class="pin">＋</view>
        <view class="flex1 tint-text bold">添加收货地址</view>
        <view class="chevron" />
      </view>
    </view>

    <!-- 送达时间 -->
    <view class="section-title">期望送达</view>
    <view class="group">
      <picker mode="date" :value="expectedDate" :start="minDate" :end="maxDate" @change="(e) => (expectedDate = e.detail.value)">
        <view class="cell" hover-class="cell-pressed">
          <text class="cell-title">日期</text>
          <text class="cell-value">{{ dateLabel }}</text>
          <view class="chevron" />
        </view>
      </picker>
      <picker :range="slots" :value="slotIndex" @change="(e) => (slotIndex = +e.detail.value)">
        <view class="cell" hover-class="cell-pressed">
          <text class="cell-title">时间段</text>
          <text class="cell-value">{{ slots[slotIndex] }}</text>
          <view class="chevron" />
        </view>
      </picker>
    </view>

    <!-- 商品 -->
    <view class="section-title">商品 · {{ count }} 件</view>
    <view class="group">
      <view v-for="i in preview?.items || []" :key="i.product_id" class="cell line">
        <product-thumb :src="i.image" :name="i.name" :size="96" :radius="18" />
        <view class="flex1 line-info">
          <view class="ellipsis bold">{{ i.name }}</view>
          <view class="muted small">{{ i.spec }} · ¥{{ money(i.price) }} × {{ i.qty }}</view>
        </view>
        <view class="price">¥{{ money(i.amount) }}</view>
      </view>
      <view class="cell">
        <text class="cell-title">运费</text>
        <text class="cell-value">免运费</text>
      </view>
      <view class="cell">
        <text class="cell-title bold">合计</text>
        <text class="price total">¥{{ money(preview?.total) }}</text>
      </view>
    </view>

    <!-- 支付方式 -->
    <view class="section-title">支付方式</view>
    <view class="group">
      <view
        v-for="m in payMethods"
        :key="m.value"
        class="cell"
        hover-class="cell-pressed"
        @tap="payMethod = m.value"
      >
        <view class="cell-icon" :style="{ background: m.color }">{{ m.icon }}</view>
        <view class="flex1">
          <view>{{ m.label }}</view>
          <view class="muted small">{{ m.desc }}</view>
        </view>
        <view class="check" :class="{ on: payMethod === m.value }">✓</view>
      </view>
    </view>

    <!-- 备注 -->
    <view class="section-title">备注</view>
    <view class="group">
      <view class="cell">
        <textarea
          v-model="remark"
          class="textarea"
          maxlength="200"
          auto-height
          placeholder="如：送到后门、提前电话联系"
          placeholder-class="placeholder"
        />
      </view>
    </view>

    <view class="bottom-bar">
      <view class="flex1">
        <view class="muted small">应付</view>
        <view class="price pay-total"><text class="yen">¥</text>{{ money(preview?.total) }}</view>
      </view>
      <view class="btn submit" :class="{ disabled: submitting }" hover-class="scale-pressed" @tap="submit">
        {{ submitting ? '提交中…' : '提交订单' }}
      </view>
    </view>

    <phone-bind v-model:show="askPhone" title="请先绑定手机号" desc="下单需要手机号，方便配送联系和订单通知" skip-text="取消"
                @done="submit" />
  </view>
</template>

<script setup>
import { computed, ref } from 'vue'
import { onLoad, onUnload } from '@dcloudio/uni-app'
import { get, post } from '@/api/request'
import { useCartStore } from '@/store/cart'
import { useUserStore } from '@/store/user'
import { dateStr, money, toast } from '@/utils'
import { payOrder } from '@/utils/pay'

const cart = useCartStore()
const userStore = useUserStore()

const preview = ref(null)
const address = ref(null)
const remark = ref('')
const payMethod = ref('wechat')
const submitting = ref(false)
const askPhone = ref(false)
const slots = ['早上 5:00-7:00', '上午 7:00-10:00', '中午 10:00-13:00', '下午 13:00-18:00']
const slotIndex = ref(0)

const tomorrow = new Date(Date.now() + 86400000)
const minDate = dateStr(new Date())
const maxDate = dateStr(new Date(Date.now() + 30 * 86400000))
const expectedDate = ref(dateStr(tomorrow))
const dateLabel = computed(() => {
  if (expectedDate.value === minDate) return `今天 ${expectedDate.value.slice(5)}`
  if (expectedDate.value === dateStr(tomorrow)) return `明天 ${expectedDate.value.slice(5)}`
  return expectedDate.value
})
const count = computed(() => (preview.value?.items || []).reduce((s, i) => s + i.qty, 0))

const payMethods = computed(() => {
  const list = [
    { value: 'wechat', label: '微信支付', desc: '推荐，支付后立即安排生产', icon: '￥', color: '#34C759' },
    { value: 'transfer', label: '对公转账', desc: '转账后上传凭证，财务核实后生产', icon: '🏦', color: '#007AFF' },
  ]
  if (userStore.user?.monthly_credit) {
    list.push({ value: 'monthly', label: '月结', desc: '本月账单统一结算', icon: '📅', color: '#AF52DE' })
  }
  return list
})

let items = []

onLoad(async () => {
  await cart.refresh()
  items = cart.items.filter((i) => i.available).map((i) => ({ product_id: i.product.id, qty: i.qty }))
  if (!items.length) {
    toast('购物车没有可购买的商品')
    return setTimeout(() => uni.navigateBack(), 800)
  }
  const [p, addrs] = await Promise.all([post('/api/orders/preview', { items }), get('/api/addresses')])
  preview.value = p
  address.value = addrs.find((a) => a.is_default) || addrs[0] || null
  if (userStore.user?.monthly_credit) payMethod.value = 'monthly'
})

uni.$on('address:selected', onAddressSelected)
onUnload(() => uni.$off('address:selected', onAddressSelected))
function onAddressSelected(a) {
  address.value = a
}

function chooseAddress() {
  uni.navigateTo({ url: '/pages/address/list?select=1' })
}

async function submit() {
  if (submitting.value) return
  if (!address.value) return toast('请先添加收货地址')
  if (!userStore.user?.phone) {
    askPhone.value = true
    return
  }
  const min = preview.value.min_order_amount
  if (min && preview.value.total < min) return toast(`起订金额 ¥${money(min)}`)
  submitting.value = true
  try {
    const order = await post('/api/orders', {
      items,
      address_id: address.value.id,
      expected_date: expectedDate.value,
      expected_slot: slots[slotIndex.value],
      remark: remark.value,
      pay_method: payMethod.value,
    })
    cart.refresh()
    if (payMethod.value === 'wechat') await payOrder(order.id)
    if (payMethod.value === 'transfer') {
      return uni.redirectTo({ url: `/pages/order/transfer?id=${order.id}` })
    }
    uni.redirectTo({ url: `/pages/order/detail?id=${order.id}` })
  } finally {
    submitting.value = false
  }
}
</script>

<style lang="scss" scoped>
.address {
  margin-top: 24rpx;
}

.addr-cell {
  padding: 32rpx;
}

.pin {
  width: 72rpx;
  height: 72rpx;
  margin-right: 24rpx;
  border-radius: 50%;
  background: $tint-light;
  color: $tint;
  font-size: 34rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.addr-main {
  font-size: 32rpx;
  font-weight: 600;
  margin-bottom: 6rpx;
}

.line-info {
  margin: 0 20rpx;
}

.total,
.pay-total {
  color: $tint;
  font-size: 36rpx;
}

.pay-total {
  font-size: 44rpx;
}

.check {
  width: 44rpx;
  height: 44rpx;
  border-radius: 50%;
  border: 3rpx solid $label-3;
  color: transparent;
  font-size: 26rpx;
  font-weight: 700;
  text-align: center;
  line-height: 38rpx;
  transition: all 0.2s $ease;
}

.check.on {
  background: $tint;
  border-color: $tint;
  color: #fff;
}

.submit {
  min-width: 260rpx;
}
</style>
