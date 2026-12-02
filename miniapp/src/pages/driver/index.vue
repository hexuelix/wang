<template>
  <view class="page">
    <view class="scan-card fade-up" hover-class="scale-pressed" @tap="scanAny">
      <view class="scan-icon">
        <view class="corner tl" /><view class="corner tr" /><view class="corner bl" /><view class="corner br" />
        <view class="scan-line" />
      </view>
      <view class="flex1">
        <view class="scan-title">扫码接单</view>
        <view class="scan-desc">扫描发货单上的二维码，进入运输流程</view>
      </view>
      <view class="chevron light" />
    </view>

    <view class="seg-wrap">
      <ios-segmented v-model="tab" :items="tabs" @change="load" />
    </view>

    <view
      v-for="(s, i) in list"
      :key="s.id"
      class="card task fade-up"
      :style="{ animationDelay: i * 40 + 'ms' }"
      hover-class="scale-pressed"
      @tap="open(s)"
    >
      <view class="between">
        <text class="bold">{{ s.shipment_no }}</text>
        <text class="tag" :class="statusColor[s.status]">{{ s.status_text }}</text>
      </view>
      <view class="muted small addr ellipsis">📍 {{ s.first_address }}<text v-if="s.stop_count > 1"> 等 {{ s.stop_count }} 个地点</text></view>
      <view class="between foot">
        <text class="muted small">{{ s.mode_text }}<text v-if="s.plate_no"> · {{ s.plate_no }}</text></text>
        <view class="progress-wrap">
          <view class="progress"><view class="progress-fill" :style="{ width: (s.signed_count / s.stop_count) * 100 + '%' }" /></view>
          <text class="small">{{ s.signed_count }}/{{ s.stop_count }}</text>
        </view>
      </view>
    </view>

    <view v-if="loaded && !list.length" class="empty">
      <view class="empty-icon">🚚</view>
      <view class="empty-title">{{ tab ? '暂无进行中的任务' : '暂无历史任务' }}</view>
      <view class="small">扫描发货单二维码即可接单</view>
    </view>
  </view>
</template>

<script setup>
import { ref } from 'vue'
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import { get } from '@/api/request'
import { scanAny } from '@/utils/scan'
import { startTracking } from '@/utils/tracker'

const tabs = [
  { label: '进行中', value: 1 },
  { label: '已完成', value: 0 },
]
const statusColor = { pending: 'tint', departed: 'blue', in_transit: 'blue', signed: 'green' }
const tab = ref(1)
const list = ref([])
const loaded = ref(false)

async function load() {
  list.value = await get('/api/driver/shipments', { active: !!tab.value })
  loaded.value = true
  // 小程序重启后，有运输中的任务就恢复位置上报
  const moving = tab.value && list.value.find((s) => ['departed', 'in_transit'].includes(s.status))
  if (moving) startTracking(moving.id)
}

onShow(load)
onPullDownRefresh(async () => {
  await load().catch(() => {})
  uni.stopPullDownRefresh()
})

function open(s) {
  uni.navigateTo({ url: `/pages/driver/task?id=${s.id}` })
}
</script>

<style lang="scss" scoped>
.scan-card {
  display: flex;
  align-items: center;
  margin: 24rpx 32rpx 40rpx;
  padding: 40rpx 36rpx;
  border-radius: $radius-lg;
  background: linear-gradient(140deg, #3a3a3c, #1c1c1e);
  color: #fff;
  box-shadow: 0 20rpx 48rpx rgba(0, 0, 0, 0.2);
  transition: transform 0.15s;
}

.scan-icon {
  position: relative;
  width: 104rpx;
  height: 104rpx;
  margin-right: 32rpx;
  overflow: hidden;
}

.corner {
  position: absolute;
  width: 30rpx;
  height: 30rpx;
  border-color: $tint;
  border-style: solid;
  border-width: 0;
}

.tl { left: 0; top: 0; border-left-width: 6rpx; border-top-width: 6rpx; border-top-left-radius: 14rpx; }
.tr { right: 0; top: 0; border-right-width: 6rpx; border-top-width: 6rpx; border-top-right-radius: 14rpx; }
.bl { left: 0; bottom: 0; border-left-width: 6rpx; border-bottom-width: 6rpx; border-bottom-left-radius: 14rpx; }
.br { right: 0; bottom: 0; border-right-width: 6rpx; border-bottom-width: 6rpx; border-bottom-right-radius: 14rpx; }

.scan-line {
  position: absolute;
  left: 14rpx;
  right: 14rpx;
  height: 4rpx;
  border-radius: 2rpx;
  background: $tint;
  box-shadow: 0 0 16rpx $tint;
  animation: scan 2s ease-in-out infinite;
}

@keyframes scan {
  0%, 100% { top: 18rpx; }
  50% { top: 82rpx; }
}

.scan-title {
  font-size: 40rpx;
  font-weight: 700;
}

.scan-desc {
  margin-top: 6rpx;
  font-size: 24rpx;
  color: rgba(235, 235, 245, 0.6);
}

.chevron.light {
  border-color: rgba(235, 235, 245, 0.4);
}

.seg-wrap {
  padding: 0 32rpx 24rpx;
}

.task {
  transition: transform 0.15s;
}

.addr {
  margin-top: 16rpx;
}

.foot {
  margin-top: 20rpx;
}

.progress-wrap {
  display: flex;
  align-items: center;
  gap: 12rpx;
}

.progress {
  width: 160rpx;
  height: 10rpx;
  border-radius: 5rpx;
  background: $fill;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  border-radius: 5rpx;
  background: $green;
  transition: width 0.5s $ease;
}
</style>
