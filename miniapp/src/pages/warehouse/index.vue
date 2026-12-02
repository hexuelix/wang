<template>
  <view class="page">
    <!-- 未登录：用后台员工账号登录 -->
    <block v-if="!user">
      <view class="login-head fade-up">
        <view class="login-icon">📦</view>
        <view class="login-title">仓库扫码</view>
        <view class="muted small">请使用管理员分配的仓管员账号登录</view>
      </view>
      <view class="group">
        <view class="cell">
          <text class="cell-label">手机号</text>
          <input v-model="phone" type="number" maxlength="11" placeholder="登录手机号" placeholder-class="placeholder" />
        </view>
        <view class="cell">
          <text class="cell-label">密码</text>
          <input v-model="password" password placeholder="登录密码" placeholder-class="placeholder" @confirm="doLogin" />
        </view>
      </view>
      <view class="section-footer">账号与后台管理网页相同，仓管员、员工、管理员均可登录</view>
      <view class="login-btn">
        <view class="btn block" :class="{ disabled: logging }" hover-class="scale-pressed" @tap="doLogin">登录</view>
      </view>
    </block>

    <block v-else>
      <view class="scan-card fade-up" hover-class="scale-pressed" @tap="scanStock()">
        <view class="scan-icon">
          <view class="corner tl" /><view class="corner tr" /><view class="corner bl" /><view class="corner br" />
          <view class="scan-line" />
        </view>
        <view class="flex1">
          <view class="scan-title">扫码出入库</view>
          <view class="scan-desc">扫描货架或包装上的库存二维码</view>
        </view>
        <view class="chevron light" />
      </view>

      <view class="stats">
        <view class="stat" :class="{ alert: summary.warn_material }" @tap="setKind('material', true)">
          <view class="stat-num">{{ summary.warn_material || 0 }}</view>
          <view class="stat-label">原料预警</view>
        </view>
        <view class="stat" :class="{ alert: summary.warn_product }" @tap="setKind('product', true)">
          <view class="stat-num">{{ summary.warn_product || 0 }}</view>
          <view class="stat-label">成品预警</view>
        </view>
        <view class="stat">
          <view class="stat-num">{{ todayCount }}</view>
          <view class="stat-label">今日出入库</view>
        </view>
      </view>

      <view class="seg-wrap">
        <ios-segmented v-model="kind" :items="kinds" />
      </view>
      <view class="filter between">
        <input v-model="keyword" class="search" placeholder="搜索名称" placeholder-class="placeholder" confirm-type="search" />
        <view class="row small" @tap="warnOnly = !warnOnly">
          <view class="check" :class="{ on: warnOnly }">{{ warnOnly ? '✓' : '' }}</view>只看预警
        </view>
      </view>

      <view class="group">
        <view v-for="i in filtered" :key="i.id" class="cell item" hover-class="cell-pressed" @tap="open(i)">
          <view class="flex1">
            <view class="bold ellipsis">{{ i.name }}</view>
            <view class="muted small">{{ i.spec || '—' }}<text v-if="i.safety_qty"> · 预警 {{ num(i.safety_qty) }}</text></view>
          </view>
          <view class="qty-box">
            <view class="qty" :class="i.warn">{{ num(i.qty) }}<text class="unit">{{ i.unit }}</text></view>
            <text v-if="i.warn !== 'normal'" class="tag" :class="WARN_COLOR[i.warn]">{{ i.warn_text }}</text>
          </view>
          <view class="chevron" />
        </view>
        <view v-if="loaded && !filtered.length" class="cell muted small">暂无物品</view>
      </view>

      <view class="logout muted small" @tap="logout">{{ user.nickname }} · 退出仓库账号</view>
    </block>
  </view>
</template>

<script setup>
import { computed, ref } from 'vue'
import { onLoad, onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import { staff, staffGet } from '@/api/request'
import { confirm, toast } from '@/utils'
import { num, WARN_COLOR } from '@/utils/stock'
import { scanStock } from '@/utils/scan'

const kinds = [
  { label: '原料', value: 'material' },
  { label: '成品', value: 'product' },
]
const user = ref(staff.user)
const phone = ref('')
const password = ref('')
const logging = ref(false)
const kind = ref('material')
const keyword = ref('')
const warnOnly = ref(false)
const items = ref([])
const summary = ref({})
const loaded = ref(false)
let next = ''

const todayCount = computed(() => Object.values(summary.value.today || {}).reduce((s, n) => s + n, 0))
const filtered = computed(() =>
  items.value.filter(
    (i) => i.kind === kind.value && (!warnOnly.value || i.warn !== 'normal') && (!keyword.value || i.name.includes(keyword.value)),
  ),
)

onLoad((q) => (next = q.next ? decodeURIComponent(q.next) : ''))
onShow(() => {
  user.value = staff.user
  if (user.value) load().catch(() => {})
})
onPullDownRefresh(async () => {
  if (user.value) await load().catch(() => {})
  uni.stopPullDownRefresh()
})

async function load() {
  const [rows, s] = await Promise.all([staffGet('/api/stock/items', { active: true }), staffGet('/api/stock/summary')])
  items.value = rows
  summary.value = s
  loaded.value = true
}

async function doLogin() {
  if (logging.value) return
  if (!/^1\d{10}$/.test(phone.value) || !password.value) return toast('请输入手机号和密码')
  logging.value = true
  try {
    user.value = await staff.login(phone.value, password.value)
    password.value = ''
    if (next) return uni.redirectTo({ url: next })
    await load()
  } catch (e) {
    toast(e.message || '登录失败')
  } finally {
    logging.value = false
  }
}

async function logout() {
  if (!(await confirm('确定退出仓库账号吗？'))) return
  staff.logout()
  user.value = null
}

function setKind(k, warn) {
  kind.value = k
  warnOnly.value = warn
}

function open(i) {
  uni.navigateTo({ url: `/pages/warehouse/item?id=${i.id}` })
}
</script>

<style lang="scss" scoped>
.login-head {
  padding: 80rpx 32rpx 48rpx;
  text-align: center;
}

.login-icon {
  font-size: 96rpx;
}

.login-title {
  margin: 16rpx 0 8rpx;
  font-size: 44rpx;
  font-weight: 700;
}

.login-btn {
  padding-top: 24rpx;
}

.scan-card {
  display: flex;
  align-items: center;
  margin: 24rpx 32rpx 32rpx;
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

.stats {
  display: flex;
  gap: 20rpx;
  margin: 0 32rpx 32rpx;
}

.stat {
  flex: 1;
  padding: 24rpx 0;
  border-radius: $radius-lg;
  background: #fff;
  text-align: center;
}

.stat.alert {
  background: rgba(255, 59, 48, 0.08);
  color: $red;
}

.stat-num {
  font-size: 44rpx;
  font-weight: 700;
}

.stat-label {
  font-size: 22rpx;
  color: $label-2;
}

.seg-wrap {
  padding: 0 32rpx 20rpx;
}

.filter {
  gap: 24rpx;
  padding: 0 32rpx 20rpx;
}

.search {
  flex: 1;
  height: 68rpx;
  padding: 0 24rpx;
  border-radius: 18rpx;
  background: $fill;
  font-size: 28rpx;
}

.check {
  width: 34rpx;
  height: 34rpx;
  margin-right: 10rpx;
  border-radius: 50%;
  border: 2rpx solid $label-2;
  font-size: 22rpx;
  line-height: 34rpx;
  text-align: center;
  color: #fff;
}

.check.on {
  border-color: $tint;
  background: $tint;
}

.item {
  padding: 24rpx 32rpx;
}

.qty-box {
  margin: 0 16rpx;
  text-align: right;
}

.qty {
  font-size: 34rpx;
  font-weight: 700;
}

.qty .unit {
  margin-left: 4rpx;
  font-size: 22rpx;
  font-weight: 400;
  color: $label-2;
}

.qty.negative,
.qty.empty {
  color: $red;
}

.qty.low {
  color: $tint;
}

.logout {
  padding: 40rpx 0 80rpx;
  text-align: center;
}
</style>
