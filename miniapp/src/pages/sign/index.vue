<template>
  <view class="page" :class="{ 'has-bar': info && !done }">
    <view v-if="error" class="empty">
      <view class="empty-icon">⚠️</view>
      <view class="empty-title">{{ error }}</view>
    </view>

    <!-- 签收完成 -->
    <view v-if="done" class="success">
      <view class="check-circle"><text class="check">✓</text></view>
      <view class="success-title">签收成功</view>
      <view class="muted">{{ finalText }}</view>
      <view class="btn secondary small home-btn" hover-class="pressed" @tap="goHome">返回首页</view>
    </view>

    <block v-else-if="info">
      <view class="card head fade-up">
        <view class="head-title">请核对货物后签字</view>
        <view class="muted small">{{ info.order_no }}</view>
        <view v-if="info.driver_name" class="driver small">
          🚚 配送司机 {{ info.driver_name }}<text v-if="info.plate_no"> · {{ info.plate_no }}</text>
        </view>
        <view class="goods">
          <view v-for="(g, i) in info.items" :key="i" class="between goods-row">
            <text>{{ g.name }}<text class="muted small"> {{ g.spec }}</text></text>
            <text class="bold">× {{ g.qty }}{{ g.unit }}</text>
          </view>
        </view>
        <view class="muted small addr">📍 {{ info.address }}</view>
      </view>

      <block v-if="info.sign.customer_sign">
        <view class="card already">
          <view class="bold">已签字</view>
          <view class="muted small">签收人 {{ info.sign.signer_name }}，等待司机确认</view>
        </view>
      </block>
      <block v-else>
        <view class="section-title">签收人</view>
        <view class="group">
          <view class="cell">
            <text class="cell-label">姓名</text>
            <input v-model="signerName" placeholder="请填写您的姓名" placeholder-class="placeholder" maxlength="16" />
          </view>
        </view>

        <view class="section-title">手写签名</view>
        <view class="group pad-group">
          <signature-pad ref="pad" :height="400" />
        </view>
        <view class="section-footer tip">签字即表示您已确认收到以上货物，数量与包装完好</view>
      </block>
    </block>

    <view v-if="info && !done && !info.sign.customer_sign" class="bottom-bar">
      <view class="btn flex1" :class="{ disabled: submitting }" hover-class="scale-pressed" @tap="submit">确认签收</view>
    </view>
  </view>
</template>

<script setup>
import { ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { get, post, upload } from '@/api/request'
import { useUserStore } from '@/store/user'
import { haptic, parseToken, toast } from '@/utils'

const userStore = useUserStore()
const info = ref(null)
const error = ref('')
const signerName = ref('')
const submitting = ref(false)
const done = ref(false)
const finalText = ref('')
const pad = ref(null)
let token = ''
let orderId = 0

// 两种进入方式：扫司机出示的签收码（t / scene），或在自己的订单详情里点签收（orderId）
onLoad(async (q) => {
  orderId = +q.orderId || 0
  token = q.t || parseToken(q.scene, 'SIGN')
  try {
    if (orderId) {
      const o = await get(`/api/orders/${orderId}`)
      info.value = {
        order_no: o.order_no,
        status: o.status,
        address: o.address,
        items: o.items,
        driver_name: o.shipment?.driver_name,
        plate_no: o.shipment?.plate_no,
        sign: o.sign,
      }
      signerName.value = o.contact_name
    } else if (token) {
      info.value = await get(`/api/sign/${token}`, null, { silent: true })
      signerName.value = info.value.default_signer || ''
    } else {
      error.value = '签收码无效'
      return
    }
    if (info.value.status === 'completed') {
      done.value = true
      finalText.value = '该订单已完成签收'
    } else if (info.value.status !== 'shipping') {
      error.value = '订单当前不在配送中'
      info.value = null
    }
  } catch (e) {
    error.value = e.message
  }
})

async function submit() {
  if (submitting.value) return
  if (!signerName.value.trim()) return toast('请填写签收人姓名')
  if (!pad.value || pad.value.isEmpty()) return toast('请先签名')
  submitting.value = true
  uni.showLoading({ title: '提交中', mask: true })
  try {
    const signature = await upload(await pad.value.exportImage(), 'sign')
    const body = { signature, signer_name: signerName.value.trim() }
    if (orderId) await post(`/api/orders/${orderId}/sign`, body)
    else await post(`/api/sign/${token}`, body)
    uni.hideLoading()
    haptic()
    done.value = true
    finalText.value = '司机确认后订单即完成，感谢您的信任'
  } catch (e) {
    uni.hideLoading()
  } finally {
    submitting.value = false
  }
}

function goHome() {
  uni.switchTab({ url: '/pages/index/index' })
}
</script>

<style lang="scss" scoped>
.head {
  margin-top: 16rpx;
  margin-bottom: 40rpx;
}

.head-title {
  font-size: 40rpx;
  font-weight: 700;
  margin-bottom: 6rpx;
}

.driver {
  margin-top: 16rpx;
  color: $blue;
}

.goods {
  margin: 24rpx 0 20rpx;
  padding: 12rpx 24rpx;
  border-radius: 16rpx;
  background: $bg-grouped;
}

.goods-row {
  padding: 12rpx 0;
}

.addr {
  line-height: 1.5;
}

.already {
  background: rgba(52, 199, 89, 0.1);
}

.pad-group {
  overflow: hidden;
}

.tip {
  margin-top: -32rpx;
}

.success {
  padding: 180rpx 48rpx 0;
  text-align: center;
}

.check-circle {
  width: 180rpx;
  height: 180rpx;
  margin: 0 auto 40rpx;
  border-radius: 50%;
  background: $green;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 20rpx 60rpx rgba(52, 199, 89, 0.35);
  animation: pop 0.5s $ease both;
}

.check {
  color: #fff;
  font-size: 96rpx;
  font-weight: 700;
}

@keyframes pop {
  0% { transform: scale(0.3); opacity: 0; }
  60% { transform: scale(1.08); opacity: 1; }
  100% { transform: scale(1); }
}

.success-title {
  font-size: 48rpx;
  font-weight: 700;
  margin-bottom: 16rpx;
}

.home-btn {
  display: inline-flex;
  margin-top: 60rpx;
}
</style>
