<template>
  <view class="page has-bar">
    <view v-if="error" class="empty">
      <view class="empty-icon">⚠️</view>
      <view class="empty-title">{{ error }}</view>
      <view class="btn small retry" hover-class="pressed" @tap="scanAny">重新扫码</view>
    </view>

    <block v-if="s">
      <view class="ship-card fade-up">
        <view class="between">
          <view>
            <view class="label">发货单</view>
            <view class="ship-no">{{ s.shipment_no }}</view>
          </view>
          <view class="truck">🚚</view>
        </view>
        <view class="stats">
          <view class="stat"><view class="stat-num">{{ s.stop_count }}</view><view class="stat-label">配送点</view></view>
          <view class="stat"><view class="stat-num">{{ s.item_total }}</view><view class="stat-label">件货物</view></view>
          <view class="stat"><view class="stat-num small-num">{{ s.mode_text }}</view><view class="stat-label">配送方式</view></view>
        </view>
      </view>

      <view v-if="s.claimed_by_other" class="card warn">
        <view class="bold">该发货单已被其他司机接单</view>
        <view class="muted small">接单司机：{{ s.driver_name }} {{ s.plate_no }}。如有疑问请联系发货员重置。</view>
      </view>

      <view class="section-title">配送点</view>
      <view class="group">
        <view v-for="(st, i) in s.stops" :key="st.id" class="cell stop">
          <view class="idx">{{ i + 1 }}</view>
          <view class="flex1">
            <view class="bold">{{ st.contact_name }}<text class="muted small"> · {{ st.item_count }} 件</text></view>
            <view class="muted small">{{ st.address }}</view>
          </view>
        </view>
      </view>

      <block v-if="!s.claimed_by_other">
        <view class="section-title">司机信息</view>
        <view class="group">
          <view class="cell">
            <text class="cell-label">姓名</text>
            <input v-model="form.driver_name" placeholder="司机姓名" placeholder-class="placeholder" maxlength="16" />
          </view>
          <view class="cell">
            <text class="cell-label">手机号</text>
            <input v-model="form.driver_phone" type="number" maxlength="11" placeholder="用于客户联系" placeholder-class="placeholder" />
          </view>
          <view class="cell">
            <text class="cell-label">车牌号</text>
            <input v-model="form.plate_no" placeholder="如 皖A12345" placeholder-class="placeholder" maxlength="10" />
          </view>
        </view>
        <view class="section-footer">信息会展示给收货客户，下次接单自动填写</view>
      </block>

      <view v-if="!s.claimed_by_other" class="bottom-bar">
        <view class="btn flex1" :class="{ disabled: submitting }" hover-class="scale-pressed" @tap="claim">确认接单</view>
      </view>
    </block>
  </view>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { get, post } from '@/api/request'
import { parseToken, toast } from '@/utils'
import { scanAny } from '@/utils/scan'

const s = ref(null)
const error = ref('')
const submitting = ref(false)
const form = reactive({ driver_name: '', driver_phone: '', plate_no: '' })
let token = ''

// 微信扫小程序码进入时参数在 scene 里（t=xxx）；小程序内扫码进入时直接带 t
onLoad(async (q) => {
  token = q.t || parseToken(q.scene)
  if (!token) {
    error.value = '二维码无效'
    return
  }
  try {
    const data = await get(`/api/driver/scan/${token}`, null, { silent: true })
    if (data.is_mine) return uni.redirectTo({ url: `/pages/driver/task?id=${data.id}` })
    s.value = data
    Object.assign(form, data.profile)
  } catch (e) {
    error.value = e.message
  }
})

async function claim() {
  if (submitting.value) return
  if (!form.driver_name.trim()) return toast('请填写姓名')
  if (!/^1\d{10}$/.test(form.driver_phone)) return toast('请填写正确的手机号')
  submitting.value = true
  try {
    const data = await post(`/api/driver/scan/${token}/claim`, form)
    toast('接单成功', 'success')
    setTimeout(() => uni.redirectTo({ url: `/pages/driver/task?id=${data.id}` }), 600)
  } finally {
    submitting.value = false
  }
}
</script>

<style lang="scss" scoped>
.retry {
  display: inline-flex;
  margin-top: 32rpx;
}

.ship-card {
  margin: 24rpx 32rpx 40rpx;
  padding: 40rpx 36rpx 32rpx;
  border-radius: $radius-lg;
  background: linear-gradient(140deg, #5ac8fa, #007aff);
  color: #fff;
  box-shadow: 0 20rpx 48rpx rgba(0, 122, 255, 0.25);
}

.label {
  font-size: 24rpx;
  opacity: 0.8;
}

.ship-no {
  margin-top: 4rpx;
  font-size: 40rpx;
  font-weight: 700;
  letter-spacing: 1rpx;
}

.truck {
  font-size: 72rpx;
}

.stats {
  display: flex;
  margin-top: 36rpx;
  padding-top: 28rpx;
  border-top: 1px solid rgba(255, 255, 255, 0.25);
}

.stat {
  flex: 1;
}

.stat-num {
  font-size: 44rpx;
  font-weight: 700;
}

.small-num {
  font-size: 30rpx;
  line-height: 62rpx;
}

.stat-label {
  font-size: 22rpx;
  opacity: 0.8;
}

.warn {
  background: rgba(255, 59, 48, 0.08);
  color: $red;
  margin-bottom: 40rpx;
}

.stop {
  align-items: flex-start;
  padding: 24rpx 32rpx;
}

.idx {
  width: 44rpx;
  height: 44rpx;
  margin-right: 20rpx;
  border-radius: 50%;
  background: $tint-light;
  color: $tint;
  font-size: 24rpx;
  font-weight: 700;
  text-align: center;
  line-height: 44rpx;
  flex-shrink: 0;
}
</style>
