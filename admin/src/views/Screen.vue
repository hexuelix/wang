<template>
  <div class="screen-root">
    <div class="stage" :style="{ transform: `scale(${scale})` }">
      <div v-if="invalid" class="invalid">
        <el-icon :size="64"><WarningFilled /></el-icon>
        <div class="invalid-title">{{ invalid }}</div>
        <div class="muted">管理员可在后台「大屏设置」复制大屏链接</div>
      </div>

      <template v-else-if="d">
        <header class="head">
          <div class="brand">
            <img src="/logo.png" alt="" />
            <h1>{{ d.title }}</h1>
            <span v-if="preview" class="preview-tag">预览 · {{ preview === 'custom' ? '自定义数据' : '真实数据' }}</span>
          </div>
          <div class="clock">
            <span v-if="offline" class="offline"><el-icon><Connection /></el-icon> 连接中断，正在重试</span>
            <span class="date">{{ dateText }}</span>
            <span class="time">{{ timeText }}</span>
          </div>
        </header>

        <section class="stats">
          <div v-for="s in statTiles" :key="s.key" class="stat">
            <div class="stat-label">{{ s.label }}</div>
            <div class="stat-value">{{ num(d.stats[s.key]) }}<small>{{ s.unit }}</small></div>
          </div>
        </section>

        <section class="body">
          <div class="col-left">
            <div class="card tasks-card">
              <div class="card-head">
                <div class="card-title">生产任务</div>
                <div class="legend">
                  <span><i class="sw producing" />生产中</span>
                  <span><i class="sw pending" />待生产</span>
                </div>
              </div>
              <div v-if="!d.tasks.length" class="empty">暂无待生产任务</div>
              <div v-else ref="taskBox" class="scroll-box">
                <div ref="taskList" class="scroll-list" :class="{ rolling: taskRolling }" :style="{ animationDuration: d.tasks.length * 3 + 's' }">
                  <div v-for="(t, i) in taskRows" :key="i" class="task">
                    <div class="task-name">
                      <b>{{ t.name }}</b>
                      <span class="muted">{{ t.spec }}</span>
                    </div>
                    <div class="task-bar">
                      <div v-if="t.producing_qty" class="seg producing" :style="{ width: (t.producing_qty / taskMax) * 100 + '%' }" />
                      <div v-if="t.pending_qty" class="seg pending" :style="{ width: (t.pending_qty / taskMax) * 100 + '%' }" />
                    </div>
                    <div class="task-total">{{ num(t.pending_qty + t.producing_qty) }}<small>{{ t.unit }}</small></div>
                    <div class="task-sub muted">生产中 {{ num(t.producing_qty) }} · 待生产 {{ num(t.pending_qty) }} · {{ t.order_count }} 单</div>
                  </div>
                </div>
              </div>
            </div>

            <div class="bottom-row">
              <div class="card trend-card">
                <div class="card-title">近 {{ d.trend.length }} 天订货件数</div>
                <div class="trend">
                  <div v-for="(t, i) in d.trend" :key="t.date" class="trend-col">
                    <div class="trend-val">{{ num(t.qty) }}</div>
                    <div class="trend-bar-wrap">
                      <div class="trend-bar" :style="{ height: Math.max((t.qty / trendMax) * 100, t.qty ? 2 : 0) + '%' }" />
                    </div>
                    <div class="trend-x" :class="{ today: i === d.trend.length - 1 }">
                      {{ i === d.trend.length - 1 ? '今天' : t.date.slice(5).replace('-', '/') }}
                    </div>
                    <div class="trend-orders muted">{{ t.orders }} 单</div>
                  </div>
                </div>
              </div>

              <div class="card events-card">
                <div class="card-title">发货动态</div>
                <div v-if="!d.events.length" class="empty small">暂无发货记录</div>
                <div v-for="(e, i) in d.events.slice(0, 6)" :key="i" class="event">
                  <span class="event-time">{{ e.time }}</span>
                  <span class="event-text">{{ e.text }}</span>
                </div>
              </div>
            </div>
          </div>

          <div class="col-right">
            <div class="card slots-card">
              <div class="card-title">出货进度</div>
              <div v-if="!d.slots.length" class="empty small">今明两天暂无订单</div>
              <div v-for="s in d.slots.slice(0, 8)" :key="s.label" class="slot">
                <div class="slot-row">
                  <span>{{ s.label }}</span>
                  <span v-if="s.total && s.done >= s.total" class="good"><el-icon><CircleCheckFilled /></el-icon> 已完成</span>
                  <span v-else class="muted"><b class="primary">{{ s.done }}</b> / {{ s.total }} 单</span>
                </div>
                <div class="progress"><div class="progress-fill" :style="{ width: (s.total ? Math.min(s.done / s.total, 1) * 100 : 0) + '%' }" /></div>
              </div>
            </div>

            <div class="card mats-card">
              <div class="card-title">原料预警 <span v-if="d.materials.length" class="count">{{ d.materials.length }}</span></div>
              <div v-if="!d.materials.length" class="empty small"><el-icon class="good"><CircleCheckFilled /></el-icon> 原料充足</div>
              <div v-for="m in d.materials.slice(0, 5)" :key="m.name + m.spec" class="mat">
                <span class="mat-status" :class="matLevel(m).cls"><el-icon><WarningFilled /></el-icon>{{ matLevel(m).text }}</span>
                <span class="mat-name">{{ m.name }} <span class="muted">{{ m.spec }}</span></span>
                <span class="mat-qty">{{ num(m.qty) }}<span class="muted"> / {{ num(m.safety_qty) }} {{ m.unit }}</span></span>
              </div>
            </div>
          </div>
        </section>
      </template>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import axios from 'axios'
import { auth } from '@/api'

const W = 1920
const H = 1080
const route = useRoute()
// 管理员在后台点「预览」时带 preview=real/custom，用登录令牌鉴权
const preview = ['real', 'custom'].includes(route.query.preview) ? route.query.preview : ''

const d = ref(null)
const invalid = ref('')
const offline = ref(false)
const scale = ref(1)
const now = ref(new Date())
const taskBox = ref()
const taskList = ref()
const taskRolling = ref(false)

const statTiles = [
  { key: 'today_orders', label: '今日订单', unit: '单' },
  { key: 'produce_qty', label: '待生产', unit: '件' },
  { key: 'producing', label: '生产中订单', unit: '单' },
  { key: 'pending_ship', label: '待发货订单', unit: '单' },
  { key: 'shipped_today', label: '今日发车', unit: '车' },
]

const num = (n) => Number(n || 0).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
const taskMax = computed(() => Math.max(1, ...d.value.tasks.map((t) => t.pending_qty + t.producing_qty)))
const trendMax = computed(() => Math.max(1, ...d.value.trend.map((t) => t.qty)))
// 列表超出高度时复制一份做无缝滚动
const taskRows = computed(() => (taskRolling.value ? [...d.value.tasks, ...d.value.tasks] : d.value.tasks))

const pad = (n) => String(n).padStart(2, '0')
const WEEK = '日一二三四五六'
const dateText = computed(() => {
  const t = now.value
  return `${t.getFullYear()}年${t.getMonth() + 1}月${t.getDate()}日 星期${WEEK[t.getDay()]}`
})
const timeText = computed(() => `${pad(now.value.getHours())}:${pad(now.value.getMinutes())}:${pad(now.value.getSeconds())}`)

function matLevel(m) {
  if (m.qty < 0) return { text: '负库存', cls: 'critical' }
  if (m.qty <= 0) return { text: '已用完', cls: 'critical' }
  return { text: '库存不足', cls: 'warning' }
}

function fit() {
  scale.value = Math.min(window.innerWidth / W, window.innerHeight / H)
}

let timer = 0
async function load() {
  clearTimeout(timer)
  const params = preview ? { token: auth.token, preview } : { key: route.query.key || '' }
  try {
    const data = await axios.get('/api/screen/data', { params, timeout: 15000 }).then((r) => r.data)
    d.value = data
    offline.value = false
    document.title = data.title
    taskRolling.value = false
    await nextTick()
    if (taskBox.value && taskList.value) taskRolling.value = taskList.value.scrollHeight > taskBox.value.clientHeight
  } catch (e) {
    if (e.response?.status === 401) {
      invalid.value = e.response.data?.detail || '大屏链接无效'
      return
    }
    offline.value = true
  }
  timer = setTimeout(load, (d.value?.refresh || 30) * 1000)
}

let clock = 0
onMounted(() => {
  fit()
  window.addEventListener('resize', fit)
  clock = setInterval(() => (now.value = new Date()), 1000)
  load()
})
onUnmounted(() => {
  window.removeEventListener('resize', fit)
  clearInterval(clock)
  clearTimeout(timer)
})
</script>

<style scoped lang="scss">
// 深色大屏；配色已按深色背景校验过对比度和色弱区分度
.screen-root {
  --surface: #121211;
  --card: #1a1a19;
  --line: rgba(255, 255, 255, 0.07);
  --text: #f0efec;
  --text-2: #c3c2b7;
  --muted: #8f8e87;
  --pending: #cc7700;
  --producing: #3987e5;
  --good: #0ca30c;
  --warning: #fab219;
  --critical: #e66767;

  position: fixed;
  inset: 0;
  overflow: hidden;
  background: var(--surface);
  color: var(--text);
  font-variant-numeric: tabular-nums;
}

.stage {
  width: 1920px;
  height: 1080px;
  padding: 28px 36px 32px;
  transform-origin: 0 0;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.muted {
  color: var(--muted);
}

.primary {
  color: var(--text);
}

.good {
  color: var(--good);
}

.head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 64px;

  .brand {
    display: flex;
    align-items: center;
    gap: 16px;

    img {
      width: 52px;
      height: 52px;
      border-radius: 12px;
    }

    h1 {
      margin: 0;
      font-size: 38px;
      font-weight: 700;
      letter-spacing: 2px;
    }
  }

  .preview-tag {
    padding: 4px 12px;
    border-radius: 999px;
    border: 1px solid var(--muted);
    color: var(--text-2);
    font-size: 16px;
  }

  .clock {
    display: flex;
    align-items: baseline;
    gap: 24px;
    color: var(--text-2);
    font-size: 22px;
  }

  .time {
    color: var(--text);
    font-size: 40px;
    font-weight: 600;
  }

  .offline {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    color: var(--warning);
    font-size: 18px;
  }
}

.stats {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 20px;
}

.stat {
  padding: 22px 28px;
  border-radius: 16px;
  background: var(--card);
  border: 1px solid var(--line);

  .stat-label {
    color: var(--text-2);
    font-size: 22px;
  }

  .stat-value {
    margin-top: 6px;
    font-size: 64px;
    font-weight: 700;
    line-height: 1.1;

    small {
      margin-left: 6px;
      font-size: 22px;
      font-weight: 400;
      color: var(--muted);
    }
  }
}

.body {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: 1fr 620px;
  gap: 20px;
}

.col-left,
.col-right {
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.card {
  padding: 22px 28px;
  border-radius: 16px;
  background: var(--card);
  border: 1px solid var(--line);
  box-shadow: none;
  overflow: hidden;

  // 覆盖全局 .card + .card 的间距，大屏用 gap 排版
  & + & {
    margin-top: 0;
  }
}

.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.card-title {
  font-size: 26px;
  font-weight: 600;
  margin-bottom: 14px;

  .count {
    margin-left: 6px;
    color: var(--warning);
  }
}

.card-head .card-title {
  margin-bottom: 0;
}

.legend {
  display: flex;
  gap: 24px;
  color: var(--text-2);
  font-size: 18px;

  span {
    display: inline-flex;
    align-items: center;
    gap: 8px;
  }
}

.sw {
  width: 14px;
  height: 14px;
  border-radius: 4px;

  &.producing {
    background: var(--producing);
  }

  &.pending {
    background: var(--pending);
  }
}

.empty {
  padding: 40px 0;
  text-align: center;
  color: var(--muted);
  font-size: 22px;

  &.small {
    padding: 16px 0;
    font-size: 18px;
  }
}

// 生产任务
.tasks-card {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.scroll-box {
  flex: 1;
  min-height: 0;
  margin-top: 10px;
  overflow: hidden;
}

.scroll-box:has(.rolling) {
  mask-image: linear-gradient(transparent, #000 32px, #000 calc(100% - 32px), transparent);
}

.scroll-list.rolling {
  animation: roll linear infinite;
}

@keyframes roll {
  to {
    transform: translateY(-50%);
  }
}

.task {
  display: grid;
  grid-template-columns: 300px 1fr 160px;
  grid-template-rows: auto auto;
  column-gap: 24px;
  align-items: center;
  padding: 10px 0;
  border-bottom: 1px solid var(--line);

  .task-name {
    grid-row: span 2;
    font-size: 24px;

    b {
      display: block;
      font-weight: 600;
    }

    span {
      font-size: 17px;
    }
  }

  .task-bar {
    display: flex;
    gap: 2px;
    height: 22px;
  }

  .seg {
    min-width: 4px;
    height: 100%;

    &.producing {
      background: var(--producing);
      border-radius: 4px 0 0 4px;
    }

    &.pending {
      background: var(--pending);
    }

    &:last-child {
      border-radius: 0 4px 4px 0;
    }

    &:first-child:last-child {
      border-radius: 4px;
    }
  }

  .task-total {
    text-align: right;
    font-size: 32px;
    font-weight: 700;

    small {
      margin-left: 4px;
      font-size: 18px;
      font-weight: 400;
      color: var(--muted);
    }
  }

  .task-sub {
    grid-column: 2 / span 2;
    font-size: 16px;
    margin-top: 2px;
  }
}

.bottom-row {
  flex-shrink: 0;
  height: 290px;
  display: grid;
  grid-template-columns: 1fr 540px;
  gap: 20px;
}

// 趋势
.trend {
  display: flex;
  height: 200px;
}

.trend-col {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;

  .trend-val {
    font-size: 18px;
    color: var(--text-2);
  }

  .trend-bar-wrap {
    flex: 1;
    width: 100%;
    display: flex;
    align-items: flex-end;
    justify-content: center;
    border-bottom: 1px solid var(--muted);
  }

  .trend-bar {
    width: 44px;
    border-radius: 4px 4px 0 0;
    background: var(--pending);
  }

  .trend-x {
    margin-top: 6px;
    font-size: 18px;
    line-height: 24px;
    color: var(--text-2);

    &.today {
      color: var(--text);
      font-weight: 600;
    }
  }

  .trend-orders {
    font-size: 15px;
  }
}

// 出货进度
.slots-card {
  flex: 1;
  min-height: 0;
}

.mats-card {
  flex-shrink: 0;
}

.slot {
  margin-bottom: 12px;

  .slot-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 20px;
    margin-bottom: 8px;

    span:last-child {
      display: inline-flex;
      align-items: center;
      gap: 4px;
    }
  }
}

.progress {
  height: 10px;
  border-radius: 5px;
  background: rgba(255, 255, 255, 0.08);
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  border-radius: 5px;
  background: var(--good);
}

// 原料预警
.mat {
  display: grid;
  grid-template-columns: 130px 1fr auto;
  align-items: center;
  gap: 12px;
  padding: 8px 0;
  font-size: 20px;
  border-bottom: 1px solid var(--line);

  &:last-child {
    border-bottom: 0;
  }

  .mat-status {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 18px;

    &.warning {
      color: var(--warning);
    }

    &.critical {
      color: var(--critical);
    }
  }

  .mat-name,
  .event-text {
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }

  .mat-qty {
    font-weight: 600;
  }
}

// 发货动态
.event {
  display: flex;
  gap: 14px;
  padding: 5px 0;
  font-size: 18px;

  .event-time {
    flex-shrink: 0;
    width: 64px;
    color: var(--muted);
  }

  .event-text {
    color: var(--text-2);
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
}

.invalid {
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 18px;
  color: var(--warning);
  font-size: 22px;

  .invalid-title {
    color: var(--text);
    font-size: 34px;
  }
}
</style>
