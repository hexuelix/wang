<template>
  <view v-if="s" class="page" :class="{ 'has-bar': s.status === 'pending' }">
    <view class="hero fade-up" :class="s.status">
      <view class="between">
        <view>
          <view class="hero-status">{{ s.status_text }}</view>
          <view class="hero-sub">{{ s.shipment_no }}<text v-if="s.plate_no"> · {{ s.plate_no }}</text></view>
        </view>
        <view class="ring">
          <view class="ring-num">{{ s.signed_count }}<text class="ring-total">/{{ s.stop_count }}</text></view>
          <view class="ring-label">已签收</view>
        </view>
      </view>
      <view v-if="moving" class="live">
        <view class="pulse" />
        <text>运输中 · 位置自动上报{{ lastReport ? `（${lastReport}）` : '' }}</text>
      </view>
      <view v-if="s.status === 'pending'" class="live">请核对货物，装车完成后点击下方「出发」</view>
      <view v-if="s.status === 'signed'" class="live">全部签收完成，辛苦了！</view>
    </view>

    <view v-if="s.path.length || mapStops.some((st) => st.lat != null)" class="map-card fade-up">
      <track-map :path="s.path" :stops="mapStops" :show-location="s.status !== 'signed'" :height="460" />
    </view>

    <view class="section-title">配送点</view>
    <view
      v-for="(st, i) in s.stops"
      :key="st.id"
      class="card stop fade-up"
      :class="{ done: st.status === 'completed' }"
      :style="{ animationDelay: i * 50 + 'ms' }"
    >
      <view class="row">
        <view class="idx">{{ st.status === 'completed' ? '✓' : i + 1 }}</view>
        <view class="flex1">
          <view class="between">
            <text class="stop-name">{{ st.contact_name }}</text>
            <text class="tag" :class="st.status === 'completed' ? 'green' : st.sign.customer_sign ? 'blue' : ''">
              {{ st.status === 'completed' ? '已签收' : st.sign.customer_sign ? '客户已签字' : st.status_text }}
            </text>
          </view>
          <view class="muted small">{{ st.order_no }}</view>
        </view>
      </view>

      <view class="addr">{{ st.address }}</view>
      <view v-if="st.expected_date" class="muted small">期望 {{ st.expected_date }} {{ st.expected_slot }}</view>
      <view v-if="st.remark" class="remark">备注：{{ st.remark }}</view>

      <view class="goods" @tap="toggle(st.id)">
        <view class="between">
          <text class="small bold">货物 {{ st.item_count }} 件</text>
          <text class="muted small">{{ expanded[st.id] ? '收起' : '展开' }}</text>
        </view>
        <view v-if="expanded[st.id]" class="goods-list">
          <view v-for="(g, gi) in st.items" :key="gi" class="between goods-row">
            <text class="small">{{ g.name }}<text class="muted"> {{ g.spec }}</text></text>
            <text class="small bold">× {{ g.qty }}{{ g.unit }}</text>
          </view>
        </view>
      </view>

      <view v-if="st.status === 'completed'" class="muted small signed-at">
        {{ st.sign.type === 'paper' ? '纸质签收单' : '电子签名' }} · {{ st.sign.completed_at }}
      </view>
      <view v-else class="actions">
        <view class="btn small gray" hover-class="pressed" @tap="nav(st)">导航</view>
        <view class="btn small gray" hover-class="pressed" @tap="call(st.contact_phone)">电话</view>
        <view
          class="btn small sign-btn"
          :class="{ disabled: s.status === 'pending' }"
          hover-class="scale-pressed"
          @tap="goSign(st)"
        >
          签收
        </view>
      </view>
    </view>

    <view v-if="s.status === 'pending'" class="bottom-bar">
      <view class="btn flex1 go" :class="{ disabled: departing }" hover-class="scale-pressed" @tap="depart">
        装车完成，出发
      </view>
    </view>
  </view>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { onLoad, onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import { get, post } from '@/api/request'
import { call, confirm, getLocation, openMap, toast } from '@/utils'
import { lastReport, startTracking } from '@/utils/tracker'

const s = ref(null)
const expanded = reactive({})
const departing = ref(false)
let id = 0

const moving = computed(() => s.value && ['departed', 'in_transit'].includes(s.value.status))
const mapStops = computed(() =>
  s.value.stops.map((st, i) => ({ lat: st.lat, lng: st.lng, label: `${i + 1} ${st.contact_name}`, done: st.status === 'completed' })),
)

async function load() {
  s.value = await get(`/api/driver/shipments/${id}`)
  uni.setNavigationBarTitle({ title: s.value.status === 'signed' ? '运输完成' : '运输任务' })
}

onLoad((q) => {
  id = q.id
})
// 上报与页面解耦：去签收页、切到导航都继续上报，全部签收后自动停止
onShow(async () => {
  await load()
  if (moving.value) startTracking(id)
})
onPullDownRefresh(async () => {
  await load().catch(() => {})
  uni.stopPullDownRefresh()
})

function toggle(stopId) {
  expanded[stopId] = !expanded[stopId]
}

function nav(st) {
  openMap({ lat: st.lat, lng: st.lng, name: st.contact_name, address: st.address })
}

async function depart() {
  if (departing.value) return
  if (!(await confirm('确认货物已全部装车，现在出发？', { confirmText: '出发' }))) return
  departing.value = true
  try {
    const loc = await getLocation()
    s.value = await post(`/api/driver/shipments/${id}/depart`, loc)
    toast('已出发，一路平安', 'success')
    startTracking(id)
  } finally {
    departing.value = false
  }
}

function goSign(st) {
  if (s.value.status === 'pending') return toast('请先点击「出发」')
  uni.navigateTo({ url: `/pages/driver/sign?id=${st.id}` })
}
</script>

<style lang="scss" scoped>
.hero {
  margin: 16rpx 32rpx 40rpx;
  padding: 40rpx 36rpx 32rpx;
  border-radius: $radius-lg;
  color: #fff;
  background: linear-gradient(140deg, #ffb340, #ff9500);
  box-shadow: 0 20rpx 48rpx rgba(255, 149, 0, 0.25);
}

.hero.departed,
.hero.in_transit {
  background: linear-gradient(140deg, #5ac8fa, #007aff);
  box-shadow: 0 20rpx 48rpx rgba(0, 122, 255, 0.25);
}

.hero.signed {
  background: linear-gradient(140deg, #4cd964, #28a745);
  box-shadow: 0 20rpx 48rpx rgba(52, 199, 89, 0.25);
}

.hero-status {
  font-size: 52rpx;
  font-weight: 700;
}

.hero-sub {
  margin-top: 6rpx;
  font-size: 24rpx;
  opacity: 0.85;
}

.ring {
  width: 150rpx;
  height: 150rpx;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.2);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}

.ring-num {
  font-size: 48rpx;
  font-weight: 700;
}

.ring-total {
  font-size: 28rpx;
  opacity: 0.8;
}

.ring-label {
  font-size: 20rpx;
  opacity: 0.85;
}

.live {
  display: flex;
  align-items: center;
  margin-top: 28rpx;
  padding-top: 24rpx;
  border-top: 1px solid rgba(255, 255, 255, 0.25);
  font-size: 24rpx;
}

.pulse {
  position: relative;
  width: 16rpx;
  height: 16rpx;
  margin-right: 16rpx;
  border-radius: 50%;
  background: #fff;
}

.pulse::after {
  content: '';
  position: absolute;
  inset: -8rpx;
  border-radius: 50%;
  border: 3rpx solid #fff;
  animation: pulse 1.6s ease-out infinite;
}

@keyframes pulse {
  from { transform: scale(0.6); opacity: 1; }
  to { transform: scale(1.8); opacity: 0; }
}

.map-card {
  margin: 0 32rpx 8rpx;
  border-radius: $radius-lg;
  overflow: hidden;
  box-shadow: 0 8rpx 32rpx rgba(0, 0, 0, 0.06);
}

.stop.done {
  opacity: 0.7;
}

.idx {
  width: 52rpx;
  height: 52rpx;
  margin-right: 20rpx;
  border-radius: 50%;
  background: $tint-light;
  color: $tint;
  font-size: 26rpx;
  font-weight: 700;
  text-align: center;
  line-height: 52rpx;
  flex-shrink: 0;
}

.stop.done .idx {
  background: rgba(52, 199, 89, 0.14);
  color: $green;
}

.stop-name {
  font-size: 34rpx;
  font-weight: 600;
}

.addr {
  margin: 20rpx 0 6rpx;
  font-size: 30rpx;
  line-height: 1.5;
}

.remark {
  margin-top: 12rpx;
  padding: 12rpx 18rpx;
  border-radius: 12rpx;
  background: rgba(255, 149, 0, 0.08);
  color: #c46a00;
  font-size: 26rpx;
}

.goods {
  margin-top: 20rpx;
  padding: 18rpx 22rpx;
  border-radius: 16rpx;
  background: $bg-grouped;
}

.goods-list {
  margin-top: 12rpx;
}

.goods-row {
  padding: 8rpx 0;
}

.signed-at {
  margin-top: 20rpx;
}

.actions {
  display: flex;
  gap: 16rpx;
  margin-top: 24rpx;
}

.actions .btn {
  flex: 1;
  height: 76rpx;
  border-radius: 20rpx;
}

.sign-btn {
  flex: 1.4 !important;
}

.go {
  background: #1c1c1e;
}
</style>
