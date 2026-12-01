<template>
  <view v-if="o" class="page has-bar">
    <view class="amount-card fade-up">
      <view class="muted small">应转账金额</view>
      <view class="price amount"><text class="yen">¥</text>{{ money(o.total_amount) }}</view>
      <view class="muted small">订单号 {{ o.order_no }}</view>
    </view>

    <view class="section-title">收款账户</view>
    <view class="group">
      <view class="cell" hover-class="cell-pressed" @tap="copy(BANK_INFO.name)">
        <text class="cell-label">户名</text><text class="flex1">{{ BANK_INFO.name }}</text><text class="copy">复制</text>
      </view>
      <view class="cell" hover-class="cell-pressed" @tap="copy(BANK_INFO.bank)">
        <text class="cell-label">开户行</text><text class="flex1">{{ BANK_INFO.bank }}</text><text class="copy">复制</text>
      </view>
      <view class="cell" hover-class="cell-pressed" @tap="copy(BANK_INFO.account.replace(/\s/g, ''))">
        <text class="cell-label">账号</text><text class="flex1 mono">{{ BANK_INFO.account }}</text><text class="copy">复制</text>
      </view>
    </view>
    <view class="section-footer tip">转账时请在备注中填写订单号，方便财务快速核对</view>

    <view class="section-title">转账凭证</view>
    <view class="group">
      <view class="cell upload-cell">
        <view v-if="voucher" class="voucher-box">
          <image :src="voucher" mode="aspectFill" class="voucher" @tap="previewVoucher" />
          <view class="remove" @tap="voucher = ''">×</view>
        </view>
        <view v-else class="upload" hover-class="pressed" @tap="choose">
          <text class="plus">＋</text>
          <text class="muted small">上传转账截图</text>
        </view>
      </view>
      <view class="cell">
        <text class="cell-label">备注</text>
        <input v-model="remark" placeholder="选填，如付款账户名" placeholder-class="placeholder" />
      </view>
    </view>

    <view class="bottom-bar">
      <view class="btn flex1" :class="{ disabled: !voucher || submitting }" hover-class="scale-pressed" @tap="submit">
        提交凭证
      </view>
    </view>
  </view>
</template>

<script setup>
import { ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { get, post, upload } from '@/api/request'
import { BANK_INFO } from '@/config'
import { chooseImages, copy, money, toast } from '@/utils'

const o = ref(null)
const voucher = ref('')
const remark = ref('')
const submitting = ref(false)

onLoad(async ({ id }) => {
  o.value = await get(`/api/orders/${id}`)
})

async function choose() {
  const [path] = await chooseImages(1, ['album', 'camera'])
  if (!path) return
  uni.showLoading({ title: '上传中' })
  try {
    voucher.value = await upload(path, 'voucher')
  } finally {
    uni.hideLoading()
  }
}

function previewVoucher() {
  uni.previewImage({ urls: [voucher.value] })
}

async function submit() {
  if (!voucher.value || submitting.value) return
  submitting.value = true
  try {
    await post(`/api/orders/${o.value.id}/transfer-voucher`, { voucher: voucher.value, remark: remark.value })
    toast('已提交，等待财务核实', 'success')
    setTimeout(() => uni.redirectTo({ url: `/pages/order/detail?id=${o.value.id}` }), 800)
  } finally {
    submitting.value = false
  }
}
</script>

<style lang="scss" scoped>
.amount-card {
  margin: 24rpx 32rpx 48rpx;
  padding: 48rpx 32rpx;
  border-radius: $radius-lg;
  background: #fff;
  text-align: center;
}

.amount {
  margin: 12rpx 0;
  font-size: 72rpx;
  color: $label;
}

.mono {
  font-variant-numeric: tabular-nums;
  letter-spacing: 1rpx;
}

.copy {
  margin-left: 16rpx;
  color: $tint;
  font-size: 26rpx;
}

.tip {
  margin-top: -32rpx;
  margin-bottom: 48rpx;
}

.upload-cell {
  padding: 32rpx;
}

.upload,
.voucher-box {
  position: relative;
  width: 220rpx;
  height: 220rpx;
  border-radius: 20rpx;
}

.upload {
  background: $fill;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}

.plus {
  font-size: 56rpx;
  color: $label-2;
  line-height: 1.2;
}

.voucher {
  width: 100%;
  height: 100%;
  border-radius: 20rpx;
}

.remove {
  position: absolute;
  top: -14rpx;
  right: -14rpx;
  width: 44rpx;
  height: 44rpx;
  line-height: 40rpx;
  text-align: center;
  border-radius: 50%;
  background: rgba(0, 0, 0, 0.6);
  color: #fff;
  font-size: 32rpx;
}
</style>
