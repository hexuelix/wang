<template>
  <view v-if="o" class="page has-bar">
    <!-- 状态 -->
    <view class="hero fade-up">
      <view class="hero-status">{{ o.status_text }}</view>
      <view class="hero-desc">{{ statusDesc }}</view>
      <view v-if="o.status !== 'cancelled'" class="steps">
        <view v-for="(s, i) in steps" :key="s" class="step" :class="{ done: i <= stepIndex, current: i === stepIndex }">
          <view class="dot"><text v-if="i < stepIndex || o.status === 'completed'">✓</text></view>
          <view class="step-label">{{ s }}</view>
        </view>
        <view class="track"><view class="track-fill" :style="{ width: (stepIndex / (steps.length - 1)) * 100 + '%' }" /></view>
      </view>
    </view>

    <!-- 客户签收入口 -->
    <view v-if="o.status === 'shipping' && !o.sign.customer_sign" class="card sign-banner" hover-class="scale-pressed" @tap="goSign">
      <view class="flex1">
        <view class="bold">货已送达？签字确认收货</view>
        <view class="muted small">也可以扫司机出示的签收码签字</view>
      </view>
      <view class="btn small">去签收</view>
    </view>
    <view v-if="o.status === 'shipping' && o.sign.customer_sign" class="card sign-banner done">
      <view class="flex1">
        <view class="bold">您已签字</view>
        <view class="muted small">等待司机确认后订单完成</view>
      </view>
      <text class="green-text bold">✓</text>
    </view>

    <!-- 物流 -->
    <block v-if="o.shipment">
      <view class="section-title">物流信息</view>
      <view class="group">
        <track-map
          v-if="showMap"
          :path="o.shipment.path"
          :driver="driverPos"
          :stops="o.lat != null ? [{ lat: o.lat, lng: o.lng, label: '收货地址', done: o.status === 'completed' }] : []"
          :height="420"
        />
        <view class="cell driver">
          <view class="avatar">{{ (o.shipment.driver_name || '司').slice(0, 1) }}</view>
          <view class="flex1">
            <view class="bold">{{ o.shipment.driver_name || '等待司机接单' }}</view>
            <view class="muted small">
              {{ o.shipment.mode_text }}<text v-if="o.shipment.plate_no"> · {{ o.shipment.plate_no }}</text>
            </view>
          </view>
          <view v-if="o.shipment.last_lat && o.status === 'shipping'" class="round-btn" hover-class="pressed" @tap="viewLocation">⌖</view>
          <view v-if="o.shipment.driver_phone" class="round-btn green" hover-class="pressed" @tap="call(o.shipment.driver_phone)">✆</view>
        </view>
        <view v-if="o.shipment.eta" class="cell">
          <text class="cell-title">预计到达</text><text class="cell-value">{{ o.shipment.eta }}</text>
        </view>
        <view class="cell timeline-cell">
          <view class="timeline">
            <view v-for="(t, i) in o.shipment.tracks" :key="i" class="tl-item" :class="{ first: i === 0 }">
              <view class="tl-dot" />
              <view class="tl-text">{{ t.text }}</view>
              <view class="tl-time">{{ t.time }}</view>
            </view>
          </view>
        </view>
      </view>
    </block>

    <!-- 签收凭证 -->
    <block v-if="hasSign">
      <view class="section-title">签收凭证</view>
      <view class="group">
        <view class="cell">
          <text class="cell-title">签收方式</text>
          <text class="cell-value">{{ o.sign.type === 'paper' ? '纸质签收单' : '电子签名' }}</text>
        </view>
        <view v-if="o.sign.signer_name" class="cell">
          <text class="cell-title">签收人</text><text class="cell-value">{{ o.sign.signer_name }}</text>
        </view>
        <view v-if="o.sign.photos.length" class="cell photos">
          <image
            v-for="(src, i) in o.sign.photos"
            :key="i"
            :src="src"
            mode="aspectFill"
            class="photo"
            @tap="preview(o.sign.photos, src)"
          />
        </view>
        <view v-if="o.sign.customer_sign || o.sign.driver_sign" class="cell sigs">
          <view v-if="o.sign.customer_sign" class="sig">
            <image :src="o.sign.customer_sign" mode="aspectFit" class="sig-img" @tap="preview([o.sign.customer_sign])" />
            <view class="muted small">收货人签名</view>
          </view>
          <view v-if="o.sign.driver_sign" class="sig">
            <image :src="o.sign.driver_sign" mode="aspectFit" class="sig-img" @tap="preview([o.sign.driver_sign])" />
            <view class="muted small">司机签名</view>
          </view>
        </view>
      </view>
    </block>

    <!-- 地址 -->
    <view class="section-title">收货信息</view>
    <view class="group">
      <view class="cell addr">
        <view class="flex1">
          <view class="bold">{{ o.contact_name }}　{{ o.contact_phone }}</view>
          <view class="muted small addr-text">{{ o.address }}</view>
        </view>
      </view>
      <view class="cell">
        <text class="cell-title">期望送达</text>
        <text class="cell-value">{{ o.expected_date }} {{ o.expected_slot }}</text>
      </view>
      <view v-if="o.remark" class="cell">
        <text class="cell-title">备注</text><text class="cell-value remark">{{ o.remark }}</text>
      </view>
    </view>

    <!-- 商品 -->
    <view class="section-title">商品清单</view>
    <view class="group">
      <view v-for="i in o.items" :key="i.product_id" class="cell">
        <product-thumb :src="i.image" :name="i.name" :size="96" :radius="18" />
        <view class="flex1 line-info">
          <view class="ellipsis">{{ i.name }}</view>
          <view class="muted small">{{ i.spec }} · ¥{{ money(i.price) }} × {{ i.qty }}</view>
        </view>
        <view class="price">¥{{ money(i.amount) }}</view>
      </view>
      <view class="cell">
        <text class="cell-title bold">实付</text>
        <text class="price total">¥{{ money(o.total_amount) }}</text>
      </view>
    </view>

    <!-- 订单信息 -->
    <view class="section-title">订单信息</view>
    <view class="group">
      <view class="cell" hover-class="cell-pressed" @tap="copy(o.order_no)">
        <text class="cell-title">订单编号</text>
        <text class="cell-value">{{ o.order_no }}</text>
        <text class="copy">复制</text>
      </view>
      <view class="cell"><text class="cell-title">下单时间</text><text class="cell-value">{{ o.created_at }}</text></view>
      <view class="cell"><text class="cell-title">支付方式</text><text class="cell-value">{{ o.pay_method_text }}</text></view>
      <view class="cell"><text class="cell-title">支付状态</text><text class="cell-value">{{ o.pay_status_text }}</text></view>
      <view v-if="o.paid_at" class="cell"><text class="cell-title">支付时间</text><text class="cell-value">{{ o.paid_at }}</text></view>
      <view v-if="rejected" class="cell">
        <text class="cell-title">凭证驳回</text><text class="cell-value red-text">{{ rejected.remark || '请重新上传' }}</text>
      </view>
      <view v-if="o.cancel_reason" class="cell">
        <text class="cell-title">取消原因</text><text class="cell-value">{{ o.cancel_reason }}</text>
      </view>
    </view>

    <view class="bottom-bar">
      <view class="btn gray small-btn" hover-class="pressed" @tap="call(SERVICE_PHONE)">客服</view>
      <view v-if="o.editable" class="btn gray small-btn" hover-class="pressed" @tap="more">更多</view>
      <view class="flex1" />
      <view v-if="canPay" class="btn main-btn" hover-class="scale-pressed" @tap="pay">
        {{ o.pay_method === 'transfer' ? '上传转账凭证' : '立即支付' }}
      </view>
      <view v-else-if="['completed', 'cancelled'].includes(o.status)" class="btn secondary main-btn" hover-class="scale-pressed" @tap="reorder">
        再来一单
      </view>
    </view>
  </view>
</template>

<script setup>
import { computed, ref } from 'vue'
import { onHide, onLoad, onPullDownRefresh, onShow, onUnload } from '@dcloudio/uni-app'
import { get, post, put } from '@/api/request'
import { SERVICE_PHONE } from '@/config'
import { call, confirm, copy, money, openMap, toast } from '@/utils'
import { payOrder } from '@/utils/pay'

const o = ref(null)
let id = 0
let timer = null

const steps = ['下单', '付款', '生产', '配送', '签收']
const STEP = { pending_pay: 0, pending_produce: 1, producing: 2, pending_ship: 2, shipping: 3, completed: 4 }
const stepIndex = computed(() => STEP[o.value.status] ?? 0)
const DESC = {
  pending_pay: '请尽快完成支付，支付后立即安排生产',
  pending_produce: '订单已确认，正在排产',
  producing: '车间正在加紧生产中',
  pending_ship: '已生产完成，等待装车发货',
  shipping: '货物正在配送途中，请保持电话畅通',
  completed: '订单已签收，感谢您的信任',
  cancelled: '订单已取消',
}
const statusDesc = computed(() => {
  if (o.value.pay_status === 'reviewing') return '转账凭证已提交，财务核实后安排生产'
  if (o.value.pay_status === 'refunding') return '订单已取消，退款将原路退回'
  return DESC[o.value.status]
})
const canPay = computed(() => o.value.status === 'pending_pay' && o.value.pay_status === 'unpaid')
const hasSign = computed(() => o.value.status === 'completed' && o.value.sign.type)
// 配送中才展示地图；签收后司机继续去下一家，不再展示轨迹
const showMap = computed(() => o.value.status === 'shipping' && (o.value.shipment.path?.length || o.value.shipment.last_lat != null))
const driverPos = computed(() => {
  const s = o.value.shipment
  if (s.last_lat == null) return null
  return { lat: s.last_lat, lng: s.last_lng, label: `${s.plate_no || s.driver_name || '司机'} · ${s.last_located_at.slice(11)} 更新` }
})
const rejected = computed(() => (o.value.pay_status === 'unpaid' ? o.value.payments.find((p) => p.status === 'rejected') : null))

async function load() {
  o.value = await get(`/api/orders/${id}`)
}

onLoad((q) => {
  id = q.id
  load()
})
// 配送中每 30 秒刷新一次物流
onShow(() => {
  if (o.value) load()
  timer = setInterval(() => o.value?.status === 'shipping' && load().catch(() => {}), 30000)
})
onHide(() => clearInterval(timer))
onUnload(() => clearInterval(timer))
onPullDownRefresh(async () => {
  await load().catch(() => {})
  uni.stopPullDownRefresh()
})

function viewLocation() {
  const s = o.value.shipment
  openMap({ lat: s.last_lat, lng: s.last_lng, name: `司机 ${s.driver_name}`, address: `最后更新 ${s.last_located_at}` })
}

function preview(urls, current) {
  uni.previewImage({ urls, current: current || urls[0] })
}

function goSign() {
  uni.navigateTo({ url: `/pages/sign/index?orderId=${id}` })
}

async function pay() {
  if (o.value.pay_method === 'transfer') return uni.navigateTo({ url: `/pages/order/transfer?id=${id}` })
  if (await payOrder(id)) load()
}

async function reorder() {
  const r = await post(`/api/orders/${id}/reorder`)
  toast(r.skipped ? `已加入购物车，${r.skipped} 件商品已下架` : '已加入购物车')
  setTimeout(() => uni.switchTab({ url: '/pages/cart/cart' }), 600)
}

function more() {
  uni.showActionSheet({
    itemList: ['修改收货地址', '修改备注', '取消订单'],
    itemColor: '#000000',
    success: async ({ tapIndex }) => {
      if (tapIndex === 0) {
        uni.$once('address:selected', async (a) => {
          o.value = await put(`/api/orders/${id}`, { address_id: a.id })
          toast('地址已修改', 'success')
        })
        uni.navigateTo({ url: '/pages/address/list?select=1' })
      } else if (tapIndex === 1) {
        uni.showModal({
          title: '修改备注',
          editable: true,
          content: o.value.remark,
          placeholderText: '如：送到后门',
          confirmColor: '#FF9500',
          success: async (r) => {
            if (r.confirm) o.value = await put(`/api/orders/${id}`, { remark: r.content || '' })
          },
        })
      } else if (tapIndex === 2) {
        const msg = o.value.pay_status === 'paid' ? '取消后款项将原路退回，确定取消吗？' : '确定取消这个订单吗？'
        if (await confirm(msg, { confirmText: '取消订单', danger: true })) {
          o.value = await post(`/api/orders/${id}/cancel`, { reason: '客户取消' })
          toast('订单已取消')
        }
      }
    },
  })
}
</script>

<style lang="scss" scoped>
.hero {
  margin: 16rpx 32rpx 32rpx;
  padding: 40rpx 36rpx 36rpx;
  border-radius: $radius-lg;
  background: linear-gradient(140deg, #ffb340 0%, #ff9500 55%, #ff7a00 100%);
  color: #fff;
  box-shadow: 0 20rpx 48rpx rgba(255, 149, 0, 0.28);
}

.hero-status {
  font-size: 52rpx;
  font-weight: 700;
}

.hero-desc {
  margin-top: 8rpx;
  font-size: 26rpx;
  opacity: 0.9;
}

.steps {
  position: relative;
  display: flex;
  justify-content: space-between;
  margin-top: 44rpx;
}

.track {
  position: absolute;
  left: 22rpx;
  right: 22rpx;
  top: 20rpx;
  height: 4rpx;
  border-radius: 2rpx;
  background: rgba(255, 255, 255, 0.35);
}

.track-fill {
  height: 100%;
  background: #fff;
  border-radius: 2rpx;
  transition: width 0.6s $ease;
}

.step {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 80rpx;
}

.dot {
  width: 44rpx;
  height: 44rpx;
  border-radius: 50%;
  background: #ffc46b;
  border: 4rpx solid rgba(255, 255, 255, 0.55);
  color: #ff9500;
  font-size: 22rpx;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
}

.step.done .dot {
  background: #fff;
  border-color: #fff;
}

.step.current .dot {
  box-shadow: 0 0 0 10rpx rgba(255, 255, 255, 0.3);
}

.step-label {
  margin-top: 12rpx;
  font-size: 22rpx;
  opacity: 0.75;
}

.step.done .step-label {
  opacity: 1;
  font-weight: 600;
}

.sign-banner {
  display: flex;
  align-items: center;
  margin-bottom: 48rpx;
  transition: transform 0.15s;
}

.driver {
  padding: 28rpx 32rpx;
}

.avatar {
  width: 84rpx;
  height: 84rpx;
  margin-right: 24rpx;
  border-radius: 50%;
  background: linear-gradient(135deg, #5ac8fa, #007aff);
  color: #fff;
  font-size: 34rpx;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
}

.round-btn {
  width: 72rpx;
  height: 72rpx;
  margin-left: 16rpx;
  border-radius: 50%;
  background: rgba(0, 122, 255, 0.12);
  color: $blue;
  font-size: 34rpx;
  display: flex;
  align-items: center;
  justify-content: center;
}

.round-btn.green {
  background: rgba(52, 199, 89, 0.14);
  color: $green;
}

.timeline-cell {
  padding-top: 32rpx;
}

.timeline {
  width: 100%;
}

.tl-item {
  position: relative;
  padding: 0 0 32rpx 44rpx;
}

.tl-item::before {
  content: '';
  position: absolute;
  left: 10rpx;
  top: 24rpx;
  bottom: -8rpx;
  width: 2rpx;
  background: rgba(60, 60, 67, 0.15);
}

.tl-item:last-child {
  padding-bottom: 0;
}

.tl-item:last-child::before {
  display: none;
}

.tl-dot {
  position: absolute;
  left: 2rpx;
  top: 10rpx;
  width: 18rpx;
  height: 18rpx;
  border-radius: 50%;
  background: rgba(60, 60, 67, 0.25);
}

.tl-item.first .tl-dot {
  background: $tint;
  box-shadow: 0 0 0 8rpx $tint-light;
}

.tl-text {
  font-size: 28rpx;
  color: $label-2;
}

.tl-item.first .tl-text {
  color: $label;
  font-weight: 600;
}

.tl-time {
  margin-top: 4rpx;
  font-size: 22rpx;
  color: $label-3;
}

.photos {
  flex-wrap: wrap;
  gap: 16rpx;
}

.photo {
  width: 190rpx;
  height: 190rpx;
  border-radius: 16rpx;
  background: $fill;
}

.sigs {
  gap: 24rpx;
}

.sig {
  flex: 1;
  text-align: center;
}

.sig-img {
  width: 100%;
  height: 180rpx;
  border-radius: 16rpx;
  background: #fafafa;
  border: 1px solid rgba(60, 60, 67, 0.12);
}

.addr {
  padding: 28rpx 32rpx;
}

.addr-text {
  margin-top: 6rpx;
  line-height: 1.5;
}

.remark {
  max-width: 440rpx;
}

.line-info {
  margin: 0 20rpx;
}

.total {
  color: $tint;
  font-size: 36rpx;
}

.copy {
  margin-left: 16rpx;
  color: $tint;
  font-size: 26rpx;
}

.small-btn {
  height: 84rpx;
  padding: 0 32rpx;
  font-size: 28rpx;
  font-weight: 500;
}

.main-btn {
  height: 84rpx;
  min-width: 240rpx;
  font-size: 30rpx;
}
</style>
