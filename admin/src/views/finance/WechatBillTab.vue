<template>
  <div>
    <div class="toolbar">
      <el-upload :show-file-list="false" :http-request="onUpload" accept=".csv,text/csv">
        <el-button type="primary" icon="Upload" :loading="loading">上传微信账单</el-button>
      </el-upload>
      <template v-if="wxpayEnabled">
        <el-date-picker v-model="billDate" type="date" value-format="YYYY-MM-DD" :disabled-date="(d) => d >= today"
                        placeholder="账单日期" style="width: 150px" />
        <el-button icon="Download" :disabled="!billDate" :loading="loading" @click="fetchBill">从微信支付获取</el-button>
      </template>
      <span class="muted small">
        商户平台 → 交易中心 → 账单下载 → 交易账单（全部，CSV），按「商户订单号」与系统收款逐笔核对；退款以后台点「已退款」为准
      </span>
    </div>

    <el-empty v-if="!res" description="上传账单后显示核对结果" />
    <template v-else>
      <div class="summary">
        <div class="cell">
          <div class="label">账单日期</div>
          <div class="value">{{ res.date_from }}<template v-if="res.date_to !== res.date_from"> ~ {{ res.date_to }}</template></div>
          <div class="muted small">{{ fileName }}</div>
        </div>
        <div class="cell">
          <div class="label">微信账单</div>
          <div class="value money">¥{{ money(res.bill.pay + res.bill.refund) }}</div>
          <div class="muted small">收款 ¥{{ money(res.bill.pay) }} · 退款 ¥{{ money(-res.bill.refund) }} · 手续费 ¥{{ money(res.bill.fee) }}</div>
        </div>
        <div class="cell">
          <div class="label">系统记录</div>
          <div class="value money">¥{{ money(res.system.pay + res.system.refund) }}</div>
          <div class="muted small">收款 ¥{{ money(res.system.pay) }} · 退款 ¥{{ money(-res.system.refund) }}</div>
        </div>
        <div class="cell" :class="res.diff ? 'bad' : 'good'">
          <div class="label">核对结果</div>
          <div class="value">{{ res.diff ? `${res.diff} 笔差异` : '全部一致' }}</div>
          <div class="muted small">一致 {{ res.matched }} 笔</div>
        </div>
      </div>

      <div class="toolbar">
        <el-segmented v-model="filter" :options="filterOptions" />
      </div>
      <el-table :data="shown">
        <el-table-column prop="time" label="时间" width="150" />
        <el-table-column label="订单" width="190">
          <template #default="{ row }">
            <el-button v-if="row.order_id" link type="primary" class="mono" @click="emit('order', row.order_id)">{{ row.order_no }}</el-button>
            <span v-else class="mono">{{ row.order_no }}</span>
            <div class="muted small">{{ row.customer }}</div>
          </template>
        </el-table-column>
        <el-table-column prop="kind_text" label="类型" width="70" align="center" />
        <el-table-column label="微信账单" width="120" align="right">
          <template #default="{ row }"><span class="money">{{ amount(row.bill_amount) }}</span></template>
        </el-table-column>
        <el-table-column label="系统" width="120" align="right">
          <template #default="{ row }"><span class="money">{{ amount(row.sys_amount) }}</span></template>
        </el-table-column>
        <el-table-column label="结果" width="130" align="center">
          <template #default="{ row }"><el-tag size="small" :type="RESULT_TYPE[row.result]">{{ row.result_text }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="note" label="说明" min-width="240" show-overflow-tooltip />
        <el-table-column label="微信订单号" min-width="200" show-overflow-tooltip>
          <template #default="{ row }"><span class="mono">{{ row.trade_no || '—' }}</span></template>
        </el-table-column>
        <template #empty><el-empty :description="filter === 'diff' ? '没有差异' : '没有记录'" /></template>
      </el-table>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { get, post } from '@/api'
import { money } from '@/utils'

const emit = defineEmits(['order'])

const RESULT_TYPE = { match: 'success', amount: 'danger', bill_only: 'warning', sys_only: 'warning' }
const today = new Date(new Date().setHours(0, 0, 0, 0))

const wxpayEnabled = ref(false)
const billDate = ref('')
const loading = ref(false)
const res = ref(null)
const fileName = ref('')
const filter = ref('diff')

const filterOptions = computed(() => [
  { label: `差异（${res.value?.diff || 0}）`, value: 'diff' },
  { label: `一致（${res.value?.matched || 0}）`, value: 'match' },
  { label: '全部', value: 'all' },
])
const shown = computed(() => {
  const items = res.value?.items || []
  if (filter.value === 'all') return items
  return items.filter((i) => (filter.value === 'match') === (i.result === 'match'))
})

const amount = (cent) => (cent == null ? '—' : `${cent < 0 ? '-' : ''}¥${money(Math.abs(cent))}`)

function show(r, name) {
  res.value = r
  fileName.value = name
  filter.value = r.diff ? 'diff' : 'all'
  ElMessage[r.diff ? 'warning' : 'success'](r.diff ? `发现 ${r.diff} 笔差异` : '账单与系统记录全部一致')
}

async function onUpload({ file }) {
  const form = new FormData()
  form.append('file', file)
  loading.value = true
  try {
    show(await post('/admin/finance/wechat-bill', form), file.name)
  } finally {
    loading.value = false
  }
}

async function fetchBill() {
  loading.value = true
  try {
    show(await post('/admin/finance/wechat-bill/fetch', { bill_date: billDate.value }, { timeout: 60000 }), `微信支付 ${billDate.value} 账单`)
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  wxpayEnabled.value = (await get('/admin/finance/config')).wxpay_enabled
})
</script>

<style scoped lang="scss">
.small {
  font-size: 12px;
}

.summary {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
  margin-bottom: 16px;
}

.cell {
  padding: 14px 16px;
  border-radius: 12px;
  background: #f7f7f9;
}

.cell.good {
  background: #eafaef;
}

.cell.bad {
  background: #fff0ef;
}

.label {
  font-size: 12px;
  color: var(--label-2);
}

.value {
  margin: 4px 0 2px;
  font-size: 20px;
  font-weight: 600;
}
</style>
