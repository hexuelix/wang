<template>
  <div class="fade-in">
    <div class="page-head no-print">
      <div>
        <h1 class="page-title">生产汇总</h1>
        <div class="page-sub">按产品汇总待生产、生产中订单的数量，方便车间排产</div>
      </div>
      <el-button icon="Printer" @click="printSheet">打印生产单</el-button>
    </div>

    <div class="card no-print">
      <div class="toolbar">
        <el-segmented v-model="dayMode" :options="dayOptions" @change="onDayMode" />
        <el-date-picker
          v-if="dayMode === 'pick'"
          v-model="pickDate"
          type="date"
          value-format="YYYY-MM-DD"
          placeholder="选择送达日期"
          @change="load"
        />
        <span class="spacer" />
        <span class="muted">按客户期望送达日期筛选</span>
      </div>
    </div>

    <!-- 打印区域 -->
    <div class="print-area">
      <div class="print-title">馒小皖 · 车间生产单 <span>{{ dateLabel }}　打印时间 {{ printedAt }}</span></div>

      <div class="summary">
        <div v-for="(r, i) in summary" :key="r.product_id" class="sum-card" :style="{ animationDelay: i * 30 + 'ms' }">
          <div class="sum-name">{{ r.name }}</div>
          <div class="muted small">{{ r.spec }}</div>
          <div class="sum-qty">{{ r.qty }}<span>{{ r.unit }}</span></div>
          <div class="muted small">{{ r.order_count }} 个订单</div>
        </div>
        <el-empty v-if="!loading && !summary.length" class="no-print" description="暂无待生产的订单" />
      </div>

      <div class="card">
        <div class="card-head no-print">
          <div class="card-title">订单明细（{{ orders.length }}）</div>
          <div>
            <el-button size="small" :disabled="!selection.length" @click="batch('start_produce')">开始生产</el-button>
            <el-button size="small" type="primary" :disabled="!selection.length" @click="batch('finish_produce')">生产完成</el-button>
          </div>
        </div>
        <el-table v-loading="loading" :data="orders" size="small" @selection-change="(v) => (selection = v)">
          <el-table-column type="selection" width="40" class-name="no-print" />
          <el-table-column label="订单号" width="170"><template #default="{ row }"><span class="mono">{{ row.order_no }}</span></template></el-table-column>
          <el-table-column prop="customer" label="客户" min-width="130" show-overflow-tooltip />
          <el-table-column label="商品（不含价格）" min-width="260">
            <template #default="{ row }">{{ row.items.map((i) => `${i.name} ×${i.qty}${i.unit}`).join('，') }}</template>
          </el-table-column>
          <el-table-column label="送达" width="200">
            <template #default="{ row }">{{ row.expected_date }} <span class="muted">{{ row.expected_slot }}</span></template>
          </el-table-column>
          <el-table-column label="状态" width="90" align="center">
            <template #default="{ row }"><el-tag size="small" :type="orderStatusType(row.status)">{{ row.status_text }}</el-tag></template>
          </el-table-column>
          <el-table-column prop="remark" label="备注" min-width="120" show-overflow-tooltip />
        </el-table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { get, post } from '@/api'
import { dateStr, orderStatusType } from '@/utils'

const refreshBadges = inject('refreshBadges', () => {})
const today = dateStr()
const tomorrow = dateStr(new Date(Date.now() + 86400000))
const dayOptions = [
  { label: '全部', value: 'all' },
  { label: `今天 ${today.slice(5)}`, value: 'today' },
  { label: `明天 ${tomorrow.slice(5)}`, value: 'tomorrow' },
  { label: '指定日期', value: 'pick' },
]
const dayMode = ref('all')
const pickDate = ref('')
const summary = ref([])
const orders = ref([])
const selection = ref([])
const loading = ref(false)
const printedAt = ref('')

const date = computed(() => ({ all: '', today, tomorrow, pick: pickDate.value || '' })[dayMode.value])
const dateLabel = computed(() => (date.value ? `送达日期 ${date.value}` : '全部日期'))

async function load() {
  loading.value = true
  try {
    const [s, o] = await Promise.all([
      get('/admin/production/summary', { expected_date: date.value }),
      get('/admin/orders', { status: 'pending_produce,producing', size: 100 }),
    ])
    summary.value = s
    orders.value = date.value ? o.items.filter((x) => x.expected_date === date.value) : o.items
  } finally {
    loading.value = false
  }
}

function onDayMode() {
  if (dayMode.value !== 'pick') load()
}

async function batch(action) {
  const r = await post('/admin/orders/batch-action', { order_ids: selection.value.map((o) => o.id), action })
  ElMessage.success(`已处理 ${r.done} 个订单`)
  refreshBadges()
  load()
}

function printSheet() {
  const d = new Date()
  printedAt.value = `${dateStr(d)} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
  setTimeout(() => window.print(), 50)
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
}

.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.print-title {
  display: none;
}

.summary {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(170px, 1fr));
  gap: 12px;
  margin: 16px 0;
}

.summary .el-empty {
  grid-column: 1 / -1;
  background: #fff;
  border-radius: 14px;
}

.sum-card {
  background: #fff;
  border-radius: 14px;
  padding: 16px 18px;
  animation: fade-in 0.35s var(--ease) both;
}

.sum-name {
  font-weight: 600;
  font-size: 15px;
}

.sum-qty {
  margin: 10px 0 2px;
  font-size: 32px;
  font-weight: 700;
  color: #e07f00;
  font-variant-numeric: tabular-nums;
}

.sum-qty span {
  margin-left: 4px;
  font-size: 14px;
  font-weight: 500;
  color: var(--label-2);
}

@media print {
  .no-print,
  :deep(.no-print) {
    display: none !important;
  }
  .print-title {
    display: block;
    font-size: 20px;
    font-weight: 700;
    margin-bottom: 12px;
  }
  .print-title span {
    font-size: 12px;
    font-weight: 400;
    margin-left: 12px;
  }
  .sum-card {
    border: 1px solid #999;
  }
}
</style>

<style>
/* 打印生产单时隐藏后台框架 */
@media print {
  aside,
  header.topbar {
    display: none !important;
  }
  body,
  .content {
    background: #fff !important;
    padding: 0 !important;
  }
}
</style>
