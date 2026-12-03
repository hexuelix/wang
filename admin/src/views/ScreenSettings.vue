<template>
  <div v-loading="!cfg" class="fade-in">
    <div class="page-head">
      <div>
        <h1 class="page-title">大屏设置</h1>
        <div class="page-sub">车间电视打开大屏链接后全屏显示，按设置的间隔自动刷新；大屏上看不出当前用的是哪套数据</div>
      </div>
    </div>

    <template v-if="cfg">
      <div class="card">
        <div class="card-title">数据来源</div>
        <div class="modes">
          <div v-for="m in MODES" :key="m.value" class="mode" :class="{ active: cfg.mode === m.value }" @click="switchMode(m.value)">
            <el-icon :size="22"><component :is="m.icon" /></el-icon>
            <div>
              <div class="mode-name">{{ m.label }} <el-tag v-if="cfg.mode === m.value" size="small" type="success" round>使用中</el-tag></div>
              <div class="muted small">{{ m.tip }}</div>
            </div>
          </div>
        </div>

        <el-form label-width="90px" class="base-form">
          <el-form-item label="大屏标题"><el-input v-model="cfg.title" maxlength="40" style="width: 320px" /></el-form-item>
          <el-form-item label="刷新间隔">
            <el-input-number v-model="cfg.refresh" :min="10" :max="600" :step="10" />
            <span class="muted unit">秒</span>
          </el-form-item>
          <el-form-item label="大屏链接">
            <el-input :model-value="link" readonly style="width: 520px">
              <template #append>
                <el-button icon="CopyDocument" @click="copy">复制</el-button>
              </template>
            </el-input>
            <el-button class="ml" icon="Monitor" @click="openLink">打开大屏</el-button>
            <el-button class="ml" icon="Refresh" @click="resetKey">重置链接</el-button>
            <div class="muted small tip">把链接在车间电视的浏览器里打开即可，不需要登录；链接泄露时点「重置链接」，旧链接立即失效</div>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" :loading="saving" @click="save()">保存</el-button>
          </el-form-item>
        </el-form>
      </div>

      <div class="card">
        <div class="card-head">
          <div>
            <div class="card-title">自定义数据</div>
            <div class="muted small">切换到「自定义数据」时大屏显示这里的内容；趋势图日期会自动显示为最近几天</div>
          </div>
          <div>
            <el-button icon="Download" @click="fillReal">用当前真实数据填充</el-button>
            <el-button icon="View" @click="previewMode('custom')">保存并预览</el-button>
            <el-button type="primary" :loading="saving" @click="save()">保存</el-button>
          </div>
        </div>

        <el-tabs v-model="tab">
          <el-tab-pane label="顶部指标" name="stats">
            <el-form label-width="110px" class="stats-form">
              <el-form-item v-for="s in STATS" :key="s.key" :label="s.label">
                <el-input-number v-model="cfg.custom.stats[s.key]" :min="0" :controls="false" />
                <span class="muted unit">{{ s.unit }}</span>
              </el-form-item>
            </el-form>
          </el-tab-pane>

          <el-tab-pane v-for="t in TABLES" :key="t.key" :label="`${t.label}（${cfg.custom[t.key].length}）`" :name="t.key">
            <div class="muted small tab-tip">{{ t.tip }}</div>
            <el-table :data="cfg.custom[t.key]" size="small" border>
              <el-table-column v-if="t.key === 'trend'" label="日期" width="100">
                <template #default="{ $index }">{{ dayLabel($index, cfg.custom.trend.length) }}</template>
              </el-table-column>
              <el-table-column v-for="c in t.cols" :key="c.prop" :label="c.label" :width="c.width" :min-width="c.minWidth">
                <template #default="{ row }">
                  <el-input-number v-if="c.num" v-model="row[c.prop]" :min="c.min ?? 0" :precision="c.precision ?? 0" :controls="false" size="small" class="full" />
                  <el-input v-else v-model="row[c.prop]" size="small" :maxlength="c.max || 64" />
                </template>
              </el-table-column>
              <el-table-column width="120" align="center">
                <template #default="{ $index }">
                  <el-button text icon="Top" :disabled="$index === 0" @click="move(t.key, $index, -1)" />
                  <el-button text type="danger" icon="Delete" @click="cfg.custom[t.key].splice($index, 1)" />
                </template>
              </el-table-column>
            </el-table>
            <el-button class="add" icon="Plus" :disabled="cfg.custom[t.key].length >= t.limit" @click="add(t)">添加一行</el-button>
          </el-tab-pane>
        </el-tabs>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { get, post, put } from '@/api'

const MODES = [
  { value: 'real', label: '真实数据', icon: 'DataLine', tip: '实时读取订单、生产、发货和库存' },
  { value: 'custom', label: '自定义数据', icon: 'EditPen', tip: '显示下方手动填写的数据，适合参观、演示' },
]
const STATS = [
  { key: 'today_orders', label: '今日订单', unit: '单' },
  { key: 'produce_qty', label: '待生产', unit: '件' },
  { key: 'producing', label: '生产中订单', unit: '单' },
  { key: 'pending_ship', label: '待发货订单', unit: '单' },
  { key: 'shipped_today', label: '今日发车', unit: '车' },
]
// limit 与后端 ScreenData 的上限一致
const TABLES = [
  {
    key: 'tasks', label: '生产任务', limit: 50, tip: '按顺序显示，超出一屏会自动滚动',
    blank: { name: '', spec: '', unit: '袋', producing_qty: 0, pending_qty: 0, order_count: 0 },
    cols: [
      { prop: 'name', label: '产品', minWidth: 140 }, { prop: 'spec', label: '规格', minWidth: 120 },
      { prop: 'unit', label: '单位', width: 80, max: 16 }, { prop: 'producing_qty', label: '生产中', num: true, width: 110 },
      { prop: 'pending_qty', label: '待生产', num: true, width: 110 }, { prop: 'order_count', label: '订单数', num: true, width: 100 },
    ],
  },
  {
    key: 'slots', label: '出货进度', limit: 20, tip: '大屏显示前 6 行',
    blank: { label: '今天 上午 7:00-10:00', done: 0, total: 0 },
    cols: [
      { prop: 'label', label: '时段', minWidth: 200 }, { prop: 'done', label: '已完成（单）', num: true, width: 130 },
      { prop: 'total', label: '共（单）', num: true, width: 130 },
    ],
  },
  {
    key: 'materials', label: '原料预警', limit: 30, tip: '大屏显示前 5 行；数量 ≤ 0 显示「已用完」，小于 0 显示「负库存」',
    blank: { name: '', spec: '', unit: 'kg', qty: 0, safety_qty: 0 },
    cols: [
      { prop: 'name', label: '原料', minWidth: 140 }, { prop: 'spec', label: '规格', minWidth: 120 },
      { prop: 'unit', label: '单位', width: 80, max: 16 },
      { prop: 'qty', label: '当前库存', num: true, min: -1e9, precision: 2, width: 120 },
      { prop: 'safety_qty', label: '预警下限', num: true, precision: 2, width: 120 },
    ],
  },
  {
    key: 'events', label: '发货动态', limit: 30, tip: '大屏显示前 7 行，从上到下由新到旧',
    blank: { time: '', text: '' },
    cols: [{ prop: 'time', label: '时间', width: 140, max: 16 }, { prop: 'text', label: '内容', minWidth: 300, max: 255 }],
  },
  {
    key: 'trend', label: '订货趋势', limit: 14, tip: '最后一行是今天，往上依次是前几天',
    blank: { date: '', orders: 0, qty: 0 },
    cols: [{ prop: 'orders', label: '订单数', num: true, width: 140 }, { prop: 'qty', label: '件数', num: true, width: 140 }],
  },
]

const cfg = ref(null)
const tab = ref('stats')
const saving = ref(false)

const link = computed(() => `${location.origin}${location.pathname}#/screen?key=${cfg.value.key}`)
const dayLabel = (i, n) => (i === n - 1 ? '今天' : `${n - 1 - i} 天前`)

async function load() {
  cfg.value = await get('/admin/screen')
}

async function save(silent = false) {
  if (!cfg.value.title.trim()) return ElMessage.warning('请填写大屏标题')
  if (Object.values(cfg.value.custom).some((v) => Array.isArray(v) && v.some((r) => 'name' in r && !r.name.trim()))) {
    return ElMessage.warning('生产任务和原料预警里有未填写名称的行')
  }
  saving.value = true
  try {
    const { key, ...body } = cfg.value
    cfg.value = await put('/admin/screen', body)
    if (!silent) ElMessage.success('已保存，大屏下次刷新时生效')
    return true
  } finally {
    saving.value = false
  }
}

async function switchMode(mode) {
  if (cfg.value.mode === mode) return
  const old = cfg.value.mode
  cfg.value.mode = mode
  if (!(await save(true).catch(() => false))) {
    cfg.value.mode = old
    return
  }
  ElMessage.success(`已切换为${MODES.find((m) => m.value === mode).label}，大屏下次刷新时生效`)
}

async function fillReal() {
  await ElMessageBox.confirm('会覆盖当前填写的自定义数据（保存后才生效），确定吗？', '用真实数据填充', { type: 'warning' })
  cfg.value.custom = await get('/admin/screen/real')
  ElMessage.success('已填充，修改后记得保存')
}

async function previewMode(mode) {
  if (await save(true)) window.open(`${location.pathname}#/screen?preview=${mode}`, '_blank')
}

function openLink() {
  window.open(link.value, '_blank')
}

async function copy() {
  try {
    await navigator.clipboard.writeText(link.value)
  } catch (e) {
    // 非 HTTPS 下没有 clipboard API
    const el = document.createElement('textarea')
    el.value = link.value
    document.body.appendChild(el)
    el.select()
    document.execCommand('copy')
    el.remove()
  }
  ElMessage.success('已复制大屏链接')
}

async function resetKey() {
  await ElMessageBox.confirm('重置后旧链接立即失效，车间电视需要重新打开新链接。确定重置吗？', '重置大屏链接', { type: 'warning' })
  cfg.value.key = (await post('/admin/screen/reset-key')).key
  ElMessage.success('已重置，请复制新链接')
}

function add(t) {
  cfg.value.custom[t.key].push({ ...t.blank })
}

function move(key, i, step) {
  const rows = cfg.value.custom[key]
  rows.splice(i + step, 0, ...rows.splice(i, 1))
}

onMounted(load)
</script>

<style scoped lang="scss">
.small {
  font-size: 12px;
}

.card-title {
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 12px;
}

.card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 8px;

  .card-title {
    margin-bottom: 4px;
  }
}

.modes {
  display: flex;
  gap: 16px;
  margin-bottom: 20px;
}

.mode {
  flex: 0 1 340px;
  display: flex;
  gap: 12px;
  padding: 16px;
  border: 1.5px solid var(--el-border-color-lighter);
  border-radius: 12px;
  cursor: pointer;
  transition: border-color 0.2s, background 0.2s;

  &:hover {
    border-color: var(--el-color-primary-light-5);
  }

  &.active {
    border-color: var(--el-color-primary);
    background: var(--el-color-primary-light-9);
    color: var(--el-color-primary-dark-2);
  }

  .mode-name {
    font-weight: 600;
    margin-bottom: 4px;
    color: var(--el-text-color-primary);
  }
}

.base-form,
.stats-form {
  max-width: 1000px;
}

.unit {
  margin-left: 8px;
}

.ml {
  margin-left: 10px;
}

.tip {
  width: 100%;
  margin-top: 4px;
  line-height: 1.5;
}

.tab-tip {
  margin-bottom: 10px;
}

.full {
  width: 100%;
}

.add {
  margin-top: 12px;
}
</style>
