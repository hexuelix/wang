<template>
  <div v-loading="!d" class="fade-in">
    <div class="page-head">
      <div>
        <h1 class="page-title">{{ greeting }}，{{ user?.nickname || '管理员' }}</h1>
        <div class="page-sub">{{ todayText }} · 今天也要卖出好馒头</div>
      </div>
      <el-button type="primary" icon="Tickets" @click="$router.push('/orders')">处理订单</el-button>
    </div>

    <template v-if="d">
      <!-- 指标 -->
      <div class="stats">
        <div class="stat">
          <div class="stat-label">今日订单</div>
          <div class="stat-value">{{ d.today_orders }}</div>
          <div class="stat-foot muted">近 7 天 {{ weekOrders }} 单</div>
        </div>
        <div class="stat">
          <div class="stat-label">今日销售额</div>
          <div class="stat-value"><span class="yen">¥</span>{{ money(d.today_sales) }}</div>
          <div class="stat-foot muted">近 7 天 ¥{{ money(weekSales) }}</div>
        </div>
        <div class="stat clickable" @click="go({ pay_status: 'reviewing' })">
          <div class="stat-label">转账凭证待审核</div>
          <div class="stat-value" :class="{ warn: d.reviewing_payments }">{{ d.reviewing_payments }}</div>
          <div class="stat-foot muted">点击去审核 →</div>
        </div>
        <div class="stat clickable" @click="$router.push('/customers')">
          <div class="stat-label">客户数</div>
          <div class="stat-value">{{ d.customers }}</div>
          <div class="stat-foot muted">查看客户 →</div>
        </div>
      </div>

      <!-- 订单流转 -->
      <div class="card">
        <div class="card-title">订单流转</div>
        <div class="pipeline">
          <div v-for="(p, i) in pipeline" :key="p.value" class="pipe" @click="go({ status: p.value })">
            <div class="pipe-num">{{ d.by_status[p.value] || 0 }}</div>
            <div class="pipe-label">{{ p.label }}</div>
            <el-icon v-if="i < pipeline.length - 1" class="pipe-arrow"><ArrowRight /></el-icon>
          </div>
        </div>
      </div>

      <div class="grid">
        <!-- 近 7 天销售 -->
        <div class="card">
          <div class="card-head">
            <div>
              <div class="card-title">近 7 天销售额</div>
              <div class="muted small">按下单日期统计，不含已取消订单</div>
            </div>
            <el-segmented v-model="trendView" :options="['图表', '表格']" size="small" />
          </div>

          <div v-if="trendView === '图表'" class="chart" @mouseleave="hover = -1">
            <div class="y-axis">
              <div v-for="t in ticks" :key="t" class="tick" :style="{ bottom: (t / maxTick) * 100 + '%' }">
                <span>{{ shortMoney(t) }}</span>
              </div>
            </div>
            <div class="plot">
              <div class="grid-layer">
                <div v-for="t in ticks" :key="'g' + t" class="grid-line" :class="{ base: t === 0 }" :style="{ bottom: (t / maxTick) * 100 + '%' }" />
              </div>
              <div
                v-for="(p, i) in d.trend"
                :key="p.date"
                class="col"
                @mouseenter="hover = i"
              >
                <div class="bar-wrap">
                  <div
                    class="bar"
                    :class="{ dim: hover >= 0 && hover !== i }"
                    :style="{ height: Math.max((p.sales / maxTick) * 100, p.sales ? 1.5 : 0) + '%' }"
                  />
                </div>
                <div class="x-label" :class="{ today: i === d.trend.length - 1 }">
                  {{ i === d.trend.length - 1 ? '今天' : p.date.slice(5).replace('-', '/') }}
                </div>
                <div v-if="hover === i" class="tip" :class="{ left: i > 4 }">
                  <div class="tip-date">{{ p.date }}</div>
                  <div class="tip-row"><span class="dot" />销售额 <b>¥{{ money(p.sales) }}</b></div>
                  <div class="tip-row muted">订单 {{ p.orders }} 单</div>
                </div>
              </div>
            </div>
          </div>

          <el-table v-else :data="[...d.trend].reverse()" size="small">
            <el-table-column prop="date" label="日期" />
            <el-table-column label="订单数" align="right"><template #default="{ row }">{{ row.orders }}</template></el-table-column>
            <el-table-column label="销售额" align="right">
              <template #default="{ row }"><span class="money">¥{{ money(row.sales) }}</span></template>
            </el-table-column>
          </el-table>
        </div>

        <!-- 待办 -->
        <div class="card">
          <div class="card-title">待办事项</div>
          <div class="todos">
            <div class="todo" @click="go({ pay_status: 'reviewing' })">
              <div class="todo-icon" style="background: #fff4e6; color: #e07f00"><el-icon><Money /></el-icon></div>
              <div class="todo-text">审核对公转账凭证</div>
              <el-tag :type="d.reviewing_payments ? 'warning' : 'info'" round>{{ d.reviewing_payments }}</el-tag>
            </div>
            <div class="todo" @click="$router.push('/production')">
              <div class="todo-icon" style="background: #fff4e6; color: #e07f00"><el-icon><Bowl /></el-icon></div>
              <div class="todo-text">待生产 / 生产中订单</div>
              <el-tag type="warning" round>{{ (d.by_status.pending_produce || 0) + (d.by_status.producing || 0) }}</el-tag>
            </div>
            <div class="todo" @click="$router.push('/shipments')">
              <div class="todo-icon" style="background: #e8f2ff; color: #007aff"><el-icon><Van /></el-icon></div>
              <div class="todo-text">待发货订单</div>
              <el-tag type="primary" round>{{ d.by_status.pending_ship || 0 }}</el-tag>
            </div>
            <div class="todo" @click="go({ pay_status: 'refunding' })">
              <div class="todo-icon" style="background: #ffeceb; color: #ff3b30"><el-icon><RefreshLeft /></el-icon></div>
              <div class="todo-text">待退款订单</div>
              <el-tag :type="d.refunding ? 'danger' : 'info'" round>{{ d.refunding }}</el-tag>
            </div>
            <div class="todo" @click="$router.push('/products')">
              <div class="todo-icon" style="background: #f2f2f7; color: #636366"><el-icon><Box /></el-icon></div>
              <div class="todo-text">库存紧张 / 缺货商品</div>
              <el-tag :type="d.low_stock ? 'warning' : 'info'" round>{{ d.low_stock }}</el-tag>
            </div>
            <div class="todo" @click="$router.push('/inventory')">
              <div class="todo-icon" style="background: #ffeceb; color: #ff3b30"><el-icon><Warning /></el-icon></div>
              <div class="todo-text">原料 / 成品库存预警</div>
              <el-tag :type="stock?.warn_total ? 'danger' : 'info'" round>{{ stock?.warn_total || 0 }}</el-tag>
            </div>
          </div>
        </div>
      </div>

      <!-- 最新订单 -->
      <div class="card">
        <div class="card-head">
          <div class="card-title">最新订单</div>
          <el-button text type="primary" @click="$router.push('/orders')">全部订单 →</el-button>
        </div>
        <el-table :data="recent" size="default" @row-click="(r) => go({ open: r.id })">
          <el-table-column label="订单号" width="190"><template #default="{ row }"><span class="mono">{{ row.order_no }}</span></template></el-table-column>
          <el-table-column prop="customer" label="客户" min-width="140" show-overflow-tooltip />
          <el-table-column label="金额" width="120" align="right">
            <template #default="{ row }"><span class="money">¥{{ money(row.total_amount) }}</span></template>
          </el-table-column>
          <el-table-column label="状态" width="100" align="center">
            <template #default="{ row }"><el-tag :type="orderStatusType(row.status)" size="small">{{ row.status_text }}</el-tag></template>
          </el-table-column>
          <el-table-column prop="created_at" label="下单时间" width="160" />
        </el-table>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { auth, get } from '@/api'
import { money, orderStatusType } from '@/utils'

const router = useRouter()
const user = auth.user
const d = ref(null)
const stock = ref(null)
const recent = ref([])
const hover = ref(-1)
const trendView = ref('图表')

const pipeline = [
  { value: 'pending_pay', label: '待支付' },
  { value: 'pending_produce', label: '待生产' },
  { value: 'producing', label: '生产中' },
  { value: 'pending_ship', label: '待发货' },
  { value: 'shipping', label: '配送中' },
  { value: 'completed', label: '已完成' },
]

const hour = new Date().getHours()
const greeting = hour < 11 ? '早上好' : hour < 14 ? '中午好' : hour < 18 ? '下午好' : '晚上好'
const week = ['日', '一', '二', '三', '四', '五', '六']
const now = new Date()
const todayText = `${now.getMonth() + 1}月${now.getDate()}日 星期${week[now.getDay()]}`

const weekSales = computed(() => d.value.trend.reduce((s, p) => s + p.sales, 0))
const weekOrders = computed(() => d.value.trend.reduce((s, p) => s + p.orders, 0))

// 纵轴取「好看」的刻度：1/2/5 × 10^n
const maxTick = computed(() => {
  const max = Math.max(...d.value.trend.map((p) => p.sales), 10000)
  const step = niceStep(max / 4)
  return Math.ceil(max / step) * step
})
const ticks = computed(() => {
  const step = maxTick.value / 4
  return [0, 1, 2, 3, 4].map((i) => i * step)
})
function niceStep(raw) {
  const p = 10 ** Math.floor(Math.log10(raw))
  const n = raw / p
  return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * p
}
function shortMoney(cent) {
  const y = cent / 100
  return y >= 10000 ? `${(y / 10000).toFixed(y % 10000 ? 1 : 0)}万` : `${y}`
}

function go(query) {
  router.push({ path: '/orders', query })
}

onMounted(async () => {
  const [dash, orders, summary] = await Promise.all([
    get('/admin/dashboard'),
    get('/admin/orders', { size: 6 }),
    get('/stock/summary', null, { silent: true }).catch(() => null),
  ])
  d.value = dash
  recent.value = orders.items
  stock.value = summary
})
</script>

<style scoped lang="scss">
.stats {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 16px;
}

.stat {
  background: #fff;
  border-radius: 14px;
  padding: 18px 20px;
  transition: transform 0.2s var(--ease), box-shadow 0.2s;
}

.stat.clickable {
  cursor: pointer;
}

.stat.clickable:hover {
  transform: translateY(-2px);
  box-shadow: 0 10px 24px rgba(0, 0, 0, 0.06);
}

.stat-label {
  color: var(--label-2);
  font-size: 13px;
}

.stat-value {
  margin: 6px 0 4px;
  font-size: 30px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.stat-value.warn {
  color: #e07f00;
}

.yen {
  font-size: 18px;
  margin-right: 2px;
}

.stat-foot {
  font-size: 12px;
}

.card-title {
  font-size: 16px;
  font-weight: 600;
}

.card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 12px;
}

.small {
  font-size: 12px;
  margin-top: 2px;
}

.pipeline {
  display: flex;
  margin-top: 14px;
}

.pipe {
  position: relative;
  flex: 1;
  padding: 10px 0;
  text-align: center;
  border-radius: 12px;
  cursor: pointer;
  transition: background 0.2s;
}

.pipe:hover {
  background: #f7f7f9;
}

.pipe-num {
  font-size: 26px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.pipe-label {
  font-size: 13px;
  color: var(--label-2);
}

.pipe-arrow {
  position: absolute;
  right: -7px;
  top: 50%;
  transform: translateY(-50%);
  color: #c7c7cc;
}

.grid {
  display: grid;
  grid-template-columns: 1.7fr 1fr;
  gap: 16px;
  margin: 16px 0;
}

.grid .card + .card {
  margin-top: 0;
}

/* 柱状图 */
.chart {
  display: flex;
  height: 250px;
  padding: 10px 0 0;
}

.y-axis {
  position: relative;
  width: 44px;
  margin-bottom: 26px;
}

.tick {
  position: absolute;
  right: 8px;
  transform: translateY(50%);
  font-size: 11px;
  color: #8e8e93;
  font-variant-numeric: tabular-nums;
}

.plot {
  position: relative;
  flex: 1;
  display: flex;
  gap: 2px;
}

/* 网格层不含底部 x 轴标签区域，和纵轴刻度对齐 */
.grid-layer {
  position: absolute;
  inset: 0 0 26px 0;
  pointer-events: none;
}

.grid-line {
  position: absolute;
  left: 0;
  right: 0;
  height: 1px;
  background: #ececf0;
}

.grid-line.base {
  background: #d1d1d6;
}

.col {
  position: relative;
  flex: 1;
  display: flex;
  flex-direction: column;
  cursor: default;
}

.bar-wrap {
  flex: 1;
  display: flex;
  align-items: flex-end;
  justify-content: center;
}

.bar {
  width: 38%;
  max-width: 34px;
  min-width: 10px;
  border-radius: 4px 4px 0 0;
  background: #ff9500;
  transition: height 0.6s var(--ease), opacity 0.2s;
}

.bar.dim {
  opacity: 0.35;
}

.x-label {
  height: 26px;
  line-height: 26px;
  text-align: center;
  font-size: 12px;
  color: #8e8e93;
}

.x-label.today {
  color: #1c1c1e;
  font-weight: 600;
}

.tip {
  position: absolute;
  top: 0;
  left: 60%;
  z-index: 5;
  min-width: 150px;
  padding: 10px 12px;
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.96);
  box-shadow: 0 8px 28px rgba(0, 0, 0, 0.14);
  font-size: 12px;
  pointer-events: none;
  animation: fade-in 0.15s ease both;
}

.tip.left {
  left: auto;
  right: 60%;
}

.tip-date {
  font-weight: 600;
  margin-bottom: 6px;
  color: #1c1c1e;
}

.tip-row {
  display: flex;
  align-items: center;
  gap: 6px;
  color: #3a3a3c;
  line-height: 1.8;
}

.tip-row b {
  margin-left: auto;
  font-variant-numeric: tabular-nums;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 2px;
  background: #ff9500;
}

/* 待办 */
.todos {
  margin-top: 10px;
}

.todo {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 11px 8px;
  border-radius: 10px;
  cursor: pointer;
  transition: background 0.2s;
}

.todo:hover {
  background: #f7f7f9;
}

.todo-icon {
  width: 34px;
  height: 34px;
  border-radius: 9px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 17px;
}

.todo-text {
  flex: 1;
}

:deep(.el-table__row) {
  cursor: pointer;
}

@media (max-width: 1100px) {
  .stats {
    grid-template-columns: repeat(2, 1fr);
  }
  .grid {
    grid-template-columns: 1fr;
  }
}
</style>
