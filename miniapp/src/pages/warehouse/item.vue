<template>
  <view class="page has-bar">
    <view v-if="error" class="empty">
      <view class="empty-icon">⚠️</view>
      <view class="empty-title">{{ error }}</view>
      <view class="btn small retry" hover-class="pressed" @tap="scanStock({ replace: true })">重新扫码</view>
    </view>

    <block v-if="item">
      <view class="item-card fade-up" :class="item.warn">
        <view class="between">
          <view class="flex1">
            <view class="label">{{ item.kind_text }}<text v-if="item.spec"> · {{ item.spec }}</text></view>
            <view class="item-name">{{ item.name }}</view>
          </view>
          <text v-if="item.warn !== 'normal'" class="warn-tag">{{ item.warn_text }}</text>
        </view>
        <view class="stats">
          <view class="stat">
            <view class="stat-num">{{ num(item.qty) }}<text class="stat-unit">{{ item.unit }}</text></view>
            <view class="stat-label">当前结存</view>
          </view>
          <view class="stat">
            <view class="stat-num small-num">{{ item.safety_qty ? num(item.safety_qty) + item.unit : '不预警' }}</view>
            <view class="stat-label">预警下限</view>
          </view>
        </view>
      </view>

      <view v-if="!item.is_active" class="card warn-card">该物品已停用，不能出入库，如需使用请联系管理员</view>

      <block v-else>
        <view class="seg-wrap">
          <ios-segmented v-model="type" :items="types" @change="onType" />
        </view>
        <view class="group">
          <view class="cell">
            <text class="cell-label">{{ type === 'check' ? '实际数量' : '数量' }}</text>
            <input v-model="qty" type="digit" :focus="focus" placeholder="请输入" placeholder-class="placeholder" />
            <text class="muted">{{ item.unit }}</text>
          </view>
          <view v-if="type === 'check' && qty !== ''" class="cell">
            <text class="cell-label">盘盈 / 盘亏</text>
            <text class="flex1" :class="diff >= 0 ? 'green-text' : 'red-text'">{{ diff >= 0 ? '+' : '' }}{{ num(diff) }} {{ item.unit }}</text>
          </view>
          <view class="cell">
            <text class="cell-label">备注</text>
            <input v-model="remark" maxlength="200" :placeholder="TIPS[type]" placeholder-class="placeholder" />
          </view>
        </view>
        <view class="section-footer">{{ FOOTERS[type] }}</view>
      </block>

      <view class="section-title">最近记录</view>
      <view class="group">
        <view v-for="lg in item.logs" :key="lg.id" class="cell log">
          <text class="tag" :class="LOG_COLOR[lg.type]">{{ lg.type_text }}</text>
          <view class="flex1 log-body">
            <view class="small ellipsis">{{ lg.remark || '—' }}</view>
            <view class="muted small">{{ lg.created_at }} · {{ lg.operator || '系统' }}</view>
          </view>
          <view class="log-qty">
            <view class="bold" :class="lg.qty >= 0 ? 'green-text' : 'red-text'">{{ lg.qty >= 0 ? '+' : '' }}{{ num(lg.qty) }}</view>
            <view class="muted small">结存 {{ num(lg.balance) }}</view>
          </view>
        </view>
        <view v-if="!item.logs.length" class="cell muted small">暂无记录</view>
      </view>

      <view class="bottom-bar">
        <view class="btn secondary" hover-class="scale-pressed" @tap="scanStock({ replace: true })">扫下一个</view>
        <view v-if="item.is_active" class="btn flex1" :class="{ disabled: submitting }" hover-class="scale-pressed" @tap="submit">
          确认{{ TEXT[type] }}
        </view>
      </view>
    </block>
  </view>
</template>

<script setup>
import { computed, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { staffGet, staffPost } from '@/api/request'
import { confirm, haptic, parseToken, toast } from '@/utils'
import { scanStock } from '@/utils/scan'
import { LOG_COLOR, num } from '@/utils/stock'

const types = [
  { label: '入库', value: 'in' },
  { label: '出库', value: 'out' },
  { label: '盘点', value: 'check' },
]
const TEXT = { in: '入库', out: '出库', check: '盘点' }
const TIPS = { in: '如 供应商、批次', out: '如 早班领料', check: '如 月底盘点' }
const FOOTERS = {
  in: '采购到货、车间生产完成后入库',
  out: '车间领料、报损等出库；成品发货在司机发车时自动扣减，不用手动出库',
  check: '填写实际清点的数量，系统按差额自动记账',
}

const item = ref(null)
const error = ref('')
const type = ref('in')
const qty = ref('')
const remark = ref('')
const submitting = ref(false)
const focus = ref(false)

const diff = computed(() => Number((Number(qty.value || 0) - item.value.qty).toFixed(3)))

// 微信扫小程序码进入时参数在 scene 里（t=xxx）；小程序内扫码进入时直接带 t；从列表进入带 id
onLoad(async (q) => {
  const token = q.t || parseToken(q.scene, 'STOCK')
  if (!token && !q.id) {
    error.value = '二维码无效'
    return
  }
  try {
    item.value = await staffGet(token ? `/api/stock/scan/${token}` : `/api/stock/items/${q.id}`, null, { silent: true })
    focus.value = true
  } catch (e) {
    if (e.status !== 401) error.value = e.message
  }
})

function onType(v) {
  qty.value = v === 'check' ? num(Math.max(item.value.qty, 0)) : ''
  remark.value = ''
}

async function submit() {
  if (submitting.value) return
  const n = Number(qty.value)
  if (qty.value === '' || Number.isNaN(n) || n < 0 || (type.value !== 'check' && n === 0)) return toast('请输入正确的数量')
  if (type.value === 'check' && diff.value !== 0) {
    const ok = await confirm(`账面 ${num(item.value.qty)}，实盘 ${num(n)}，将${diff.value > 0 ? '盘盈' : '盘亏'} ${num(Math.abs(diff.value))}${item.value.unit}`, { title: '确认盘点' })
    if (!ok) return
  }
  submitting.value = true
  try {
    const data = await staffPost(`/api/stock/items/${item.value.id}/move`, { type: type.value, qty: n, remark: remark.value })
    item.value = data
    haptic()
    toast(`${TEXT[type.value]}成功，结存 ${num(data.qty)}${data.unit}`)
    qty.value = type.value === 'check' ? num(data.qty) : ''
    remark.value = ''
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

.item-card {
  margin: 24rpx 32rpx 32rpx;
  padding: 40rpx 36rpx 32rpx;
  border-radius: $radius-lg;
  background: linear-gradient(140deg, #34c759, #248a3d);
  color: #fff;
  box-shadow: 0 20rpx 48rpx rgba(52, 199, 89, 0.25);
}

.item-card.low {
  background: linear-gradient(140deg, #ffb340, #ff9500);
  box-shadow: 0 20rpx 48rpx rgba(255, 149, 0, 0.25);
}

.item-card.empty,
.item-card.negative {
  background: linear-gradient(140deg, #ff6961, #ff3b30);
  box-shadow: 0 20rpx 48rpx rgba(255, 59, 48, 0.25);
}

.label {
  font-size: 24rpx;
  opacity: 0.85;
}

.item-name {
  margin-top: 4rpx;
  font-size: 40rpx;
  font-weight: 700;
}

.warn-tag {
  padding: 6rpx 18rpx;
  border-radius: 20rpx;
  background: rgba(255, 255, 255, 0.25);
  font-size: 24rpx;
  font-weight: 600;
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
  font-size: 52rpx;
  font-weight: 700;
}

.stat-unit {
  margin-left: 6rpx;
  font-size: 26rpx;
  font-weight: 400;
}

.small-num {
  font-size: 32rpx;
  line-height: 72rpx;
}

.stat-label {
  font-size: 22rpx;
  opacity: 0.85;
}

.warn-card {
  background: rgba(255, 59, 48, 0.08);
  color: $red;
}

.seg-wrap {
  padding: 0 32rpx 24rpx;
}

.log {
  padding: 20rpx 32rpx;
}

.log-body {
  margin: 0 20rpx;
}

.log-qty {
  text-align: right;
}
</style>
