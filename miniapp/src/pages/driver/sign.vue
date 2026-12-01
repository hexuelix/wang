<template>
  <view v-if="st" class="page has-bar">
    <!-- 配送点信息 -->
    <view class="card info fade-up">
      <view class="between">
        <text class="name">{{ st.contact_name }}</text>
        <view class="call" hover-class="pressed" @tap="call(st.contact_phone)">✆ {{ st.contact_phone }}</view>
      </view>
      <view class="muted small addr">{{ st.address }}</view>
      <view class="goods">
        <view v-for="(g, i) in st.items" :key="i" class="between goods-row">
          <text class="small">{{ g.name }}<text class="muted"> {{ g.spec }}</text></text>
          <text class="small bold">× {{ g.qty }}{{ g.unit }}</text>
        </view>
      </view>
    </view>

    <view class="seg-wrap">
      <ios-segmented v-model="mode" :items="modes" />
    </view>

    <!-- 方式一：纸质签收单 -->
    <block v-if="mode === 'paper'">
      <view class="section-title">签收单照片</view>
      <view class="group">
        <view class="cell photos">
          <view v-for="(p, i) in photos" :key="p" class="photo-box">
            <image :src="p" mode="aspectFill" class="photo" @tap="previewPhotos(p)" />
            <view class="remove" @tap="photos.splice(i, 1)">×</view>
          </view>
          <view v-if="photos.length < 9" class="photo-add" hover-class="pressed" @tap="addPhotos">
            <text class="camera">📷</text>
            <text class="muted small">拍照上传</text>
          </view>
        </view>
      </view>
      <view class="section-footer tip">请客户在纸质送货单上签字后，拍摄清晰完整的照片上传</view>
    </block>

    <!-- 方式二：电子签名 -->
    <block v-else>
      <view class="section-title">收货人签字</view>

      <view v-if="st.sign.customer_sign" class="group">
        <view class="cell signed">
          <image :src="st.sign.customer_sign" mode="aspectFit" class="signed-img" />
        </view>
        <view class="cell">
          <text class="cell-title">签收人</text>
          <text class="cell-value">{{ st.sign.signer_name || '-' }}</text>
          <text class="green-text bold ok">✓</text>
        </view>
      </view>

      <block v-else>
        <view class="sub-seg">
          <ios-segmented v-model="customerWay" :items="customerWays" @change="onWayChange" />
        </view>

        <view v-if="customerWay === 'here'" class="group">
          <view class="cell">
            <text class="cell-label">签收人</text>
            <input v-model="signerName" placeholder="收货人姓名" placeholder-class="placeholder" maxlength="16" />
          </view>
          <view class="pad-cell">
            <signature-pad ref="customerPad" placeholder="请收货人在此签名" />
          </view>
        </view>

        <view v-else class="group qr-group">
          <view class="qr-box">
            <image v-if="qrcode" :src="qrcode" class="qr" mode="aspectFit" />
            <view v-else class="qr qr-loading">生成中…</view>
          </view>
          <view class="qr-title">请收货人用微信扫一扫</view>
          <view class="muted small qr-desc">客户在自己手机上签字后，这里会自动显示</view>
          <view class="waiting"><view class="spinner" />等待客户签字</view>
        </view>
      </block>

      <view class="section-title">司机签字</view>
      <view class="group">
        <view class="pad-cell">
          <signature-pad ref="driverPad" :height="300" placeholder="司机在此签名确认" />
        </view>
      </view>
    </block>

    <view class="section-title">备注</view>
    <view class="group">
      <view class="cell">
        <input v-model="remark" placeholder="选填，如货物少件、包装破损等" placeholder-class="placeholder" />
      </view>
    </view>

    <view class="bottom-bar">
      <view class="btn flex1" :class="{ disabled: submitting }" hover-class="scale-pressed" @tap="submit">
        {{ submitting ? '提交中…' : '确认签收' }}
      </view>
    </view>
  </view>
</template>

<script setup>
import { ref } from 'vue'
import { onHide, onLoad, onShow, onUnload } from '@dcloudio/uni-app'
import { get, post, upload } from '@/api/request'
import { call, chooseImages, getLocation, haptic, toast } from '@/utils'

const modes = [
  { label: '纸质签收单', value: 'paper' },
  { label: '电子签名', value: 'electronic' },
]
const customerWays = [
  { label: '在本机签字', value: 'here' },
  { label: '客户手机签', value: 'remote' },
]

const st = ref(null)
const mode = ref('paper')
const customerWay = ref('here')
const photos = ref([])
const signerName = ref('')
const remark = ref('')
const qrcode = ref('')
const submitting = ref(false)
const customerPad = ref(null)
const driverPad = ref(null)
let id = 0
let poll = null

async function load() {
  st.value = await get(`/api/driver/orders/${id}`)
  if (st.value.status === 'completed') {
    toast('该订单已签收')
    setTimeout(() => uni.navigateBack(), 800)
  }
}

onLoad(async (q) => {
  id = q.id
  await load()
  // 客户已在自己手机上签过字，直接切到电子签名
  if (st.value.sign.customer_sign) mode.value = 'electronic'
  signerName.value = st.value.contact_name
})
onShow(() => customerWay.value === 'remote' && startPolling())
onHide(stopPolling)
onUnload(stopPolling)

async function onWayChange(v) {
  if (v !== 'remote') return stopPolling()
  if (!qrcode.value) qrcode.value = (await get(`/api/driver/orders/${id}/sign-code`)).qrcode
  startPolling()
}

// 轮询客户是否已在手机上签字
function startPolling() {
  stopPolling()
  poll = setInterval(async () => {
    const data = await get(`/api/driver/orders/${id}`, null, { silent: true }).catch(() => null)
    if (data?.sign.customer_sign) {
      st.value = data
      stopPolling()
      haptic()
      toast('客户已签字', 'success')
    }
  }, 3000)
}

function stopPolling() {
  clearInterval(poll)
  poll = null
}

async function addPhotos() {
  const paths = await chooseImages(9 - photos.value.length)
  if (!paths.length) return
  uni.showLoading({ title: '上传中', mask: true })
  try {
    for (const p of paths) photos.value.push(await upload(p, 'receipt'))
  } finally {
    uni.hideLoading()
  }
}

function previewPhotos(current) {
  uni.previewImage({ urls: photos.value, current })
}

async function uploadPad(pad) {
  return upload(await pad.exportImage(), 'sign')
}

async function submit() {
  if (submitting.value) return
  const body = { sign_type: mode.value, remark: remark.value, signer_name: '' }

  if (mode.value === 'paper') {
    if (!photos.value.length) return toast('请上传签收单照片')
    body.photos = photos.value
  } else {
    const needCustomerPad = !st.value.sign.customer_sign
    if (needCustomerPad && customerWay.value === 'remote') return toast('请等待客户在手机上签字')
    if (needCustomerPad && (!customerPad.value || customerPad.value.isEmpty())) return toast('请收货人签字')
    if (needCustomerPad && !signerName.value.trim()) return toast('请填写签收人姓名')
    if (!driverPad.value || driverPad.value.isEmpty()) return toast('请司机签字')
  }

  submitting.value = true
  uni.showLoading({ title: '提交中', mask: true })
  try {
    if (mode.value === 'electronic') {
      if (!st.value.sign.customer_sign) {
        body.customer_sign = await uploadPad(customerPad.value)
        body.signer_name = signerName.value.trim()
      }
      body.driver_sign = await uploadPad(driverPad.value)
    }
    Object.assign(body, await getLocation())
    const res = await post(`/api/driver/orders/${id}/sign`, body)
    uni.hideLoading()
    haptic()
    toast(res.shipment_status === 'signed' ? '全部签收完成' : '签收成功', 'success')
    setTimeout(() => uni.navigateBack(), 900)
  } catch (e) {
    uni.hideLoading()
  } finally {
    submitting.value = false
  }
}
</script>

<style lang="scss" scoped>
.info {
  margin-top: 16rpx;
  margin-bottom: 32rpx;
}

.name {
  font-size: 38rpx;
  font-weight: 700;
}

.call {
  padding: 8rpx 20rpx;
  border-radius: 28rpx;
  background: rgba(52, 199, 89, 0.14);
  color: #248a3d;
  font-size: 26rpx;
}

.addr {
  margin-top: 10rpx;
  line-height: 1.5;
}

.goods {
  margin-top: 20rpx;
  padding: 12rpx 22rpx;
  border-radius: 16rpx;
  background: $bg-grouped;
}

.goods-row {
  padding: 8rpx 0;
}

.seg-wrap {
  padding: 0 32rpx 40rpx;
}

.sub-seg {
  padding: 0 32rpx 20rpx;
}

.tip {
  margin-top: -32rpx;
  margin-bottom: 48rpx;
}

.photos {
  flex-wrap: wrap;
  gap: 16rpx;
  padding: 28rpx 32rpx;
}

.photo-box,
.photo-add {
  position: relative;
  width: 196rpx;
  height: 196rpx;
  border-radius: 18rpx;
}

.photo {
  width: 100%;
  height: 100%;
  border-radius: 18rpx;
}

.photo-add {
  background: $fill;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}

.camera {
  font-size: 52rpx;
  margin-bottom: 4rpx;
}

.remove {
  position: absolute;
  top: -12rpx;
  right: -12rpx;
  width: 44rpx;
  height: 44rpx;
  line-height: 40rpx;
  text-align: center;
  border-radius: 50%;
  background: rgba(0, 0, 0, 0.6);
  color: #fff;
  font-size: 30rpx;
}

.pad-cell {
  position: relative;
  padding: 0;
}

.pad-cell::before {
  content: '';
  position: absolute;
  left: 32rpx;
  right: 0;
  top: 0;
  height: 1px;
  background: $separator;
  transform: scaleY(0.5);
  z-index: 1;
}

.signed {
  justify-content: center;
}

.signed-img {
  width: 100%;
  height: 260rpx;
}

.ok {
  margin-left: 16rpx;
}

.qr-group {
  padding: 48rpx 32rpx 40rpx;
  text-align: center;
}

.qr-box {
  display: inline-block;
  padding: 20rpx;
  border-radius: 28rpx;
  background: #fff;
  box-shadow: 0 8rpx 40rpx rgba(0, 0, 0, 0.08);
}

.qr {
  width: 380rpx;
  height: 380rpx;
  display: block;
}

.qr-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  color: $label-3;
}

.qr-title {
  margin-top: 32rpx;
  font-size: 34rpx;
  font-weight: 600;
}

.qr-desc {
  margin-top: 8rpx;
}

.waiting {
  display: inline-flex;
  align-items: center;
  margin-top: 28rpx;
  padding: 12rpx 28rpx;
  border-radius: 32rpx;
  background: $fill;
  color: $label-2;
  font-size: 26rpx;
}

.spinner {
  width: 26rpx;
  height: 26rpx;
  margin-right: 12rpx;
  border-radius: 50%;
  border: 4rpx solid rgba(60, 60, 67, 0.2);
  border-top-color: $label-2;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}
</style>
