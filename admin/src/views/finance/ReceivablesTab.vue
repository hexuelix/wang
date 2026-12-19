<template>
  <div>
    <div class="toolbar">
      <el-input v-model="keyword" placeholder="客户 / 联系人 / 电话" prefix-icon="Search" clearable style="width: 240px" @change="load" />
      <span class="muted small">月结客户未结算的订单，账龄按下单日期计算；客户打款后点「收款核销」</span>
      <span class="spacer" />
      <span class="sum">合计应收 <b class="money">¥{{ money(totals.amount) }}</b>（{{ totals.order_count || 0 }} 单）</span>
    </div>

    <el-table v-loading="loading" :data="rows" show-summary :summary-method="summary">
      <el-table-column label="客户" min-width="180">
        <template #default="{ row }">
          <div class="name">{{ row.customer }}</div>
          <div class="muted small">{{ row.contact_name }} {{ row.phone }}<span v-if="!row.monthly_credit"> · 已取消月结</span></div>
        </template>
      </el-table-column>
      <el-table-column prop="order_count" label="订单数" width="80" align="right" />
      <el-table-column label="应收金额" width="120" align="right">
        <template #default="{ row }"><span class="money">¥{{ money(row.amount) }}</span></template>
      </el-table-column>
      <el-table-column v-for="b in buckets" :key="b.key" :label="b.label" width="110" align="right">
        <template #default="{ row }">
          <span v-if="row[b.key]" class="money" :class="{ overdue: b.key !== 'd30' }">¥{{ money(row[b.key]) }}</span>
          <span v-else class="muted">—</span>
        </template>
      </el-table-column>
      <el-table-column prop="oldest" label="最早欠款" width="110" />
      <el-table-column label="" width="190" align="right" fixed="right">
        <template #default="{ row }">
          <el-button text type="primary" @click="emit('statement', { id: row.customer_id, name: row.customer })">对账单</el-button>
          <el-button text type="success" @click="openSettle(row)">收款核销</el-button>
        </template>
      </el-table-column>
      <template #empty><el-empty description="没有未结算的月结订单" /></template>
    </el-table>

    <el-dialog append-to-body v-model="dialog" :title="`收款核销 · ${current?.customer}`" width="720px">
      <el-table ref="tableRef" v-loading="ordersLoading" :data="orders" max-height="320" row-key="id"
                @selection-change="(v) => (selected = v)">
        <el-table-column type="selection" width="40" />
        <el-table-column label="订单号" width="190">
          <template #default="{ row }">
            <el-button link type="primary" class="mono" @click="emit('order', row.id)">{{ row.order_no }}</el-button>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="下单时间" width="150" />
        <el-table-column prop="status_text" label="状态" width="80" />
        <el-table-column label="账龄" width="80" align="right">
          <template #default="{ row }">{{ row.days }} 天</template>
        </el-table-column>
        <el-table-column label="金额" align="right">
          <template #default="{ row }"><span class="money">¥{{ money(row.amount) }}</span></template>
        </el-table-column>
      </el-table>
      <el-form label-width="90px" class="settle-form" @submit.prevent>
        <el-form-item label="本次收款">
          <span class="money big">¥{{ money(selectedAmount) }}</span>
          <span class="muted">（{{ selected.length }} 单，按订单全额核销）</span>
        </el-form-item>
        <el-form-item label="收款方式">
          <el-radio-group v-model="form.method">
            <el-radio-button v-for="m in PAYMENT_METHODS" :key="m.value" :value="m.value">{{ m.label }}</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="流水号">
          <el-input v-model="form.trade_no" placeholder="银行回单流水号 / 交易单号，方便日后查账" maxlength="64" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" placeholder="如：11 月货款" maxlength="200" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :disabled="!selected.length" :loading="saving" @click="settle">确认收款</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { get, post } from '@/api'
import { PAYMENT_METHODS, money } from '@/utils'

const emit = defineEmits(['order', 'statement', 'changed'])

const keyword = ref('')
const rows = ref([])
const totals = ref({})
const buckets = ref([])
const loading = ref(false)

async function load() {
  loading.value = true
  try {
    const res = await get('/admin/finance/receivables', { keyword: keyword.value })
    rows.value = res.items
    totals.value = res.totals
    buckets.value = res.buckets
  } finally {
    loading.value = false
  }
}

function summary({ columns }) {
  const t = totals.value
  return columns.map((c, i) => {
    if (i === 0) return '合计'
    if (i === 1) return t.order_count ?? ''
    if (i === 2) return `¥${money(t.amount)}`
    const b = buckets.value[i - 3]
    return b ? `¥${money(t[b.key])}` : ''
  })
}

const dialog = ref(false)
const current = ref(null)
const orders = ref([])
const ordersLoading = ref(false)
const selected = ref([])
const saving = ref(false)
const tableRef = ref()
const form = ref({ method: 'transfer', trade_no: '', remark: '' })
const selectedAmount = computed(() => selected.value.reduce((s, o) => s + o.amount, 0))

async function openSettle(row) {
  current.value = row
  form.value = { method: 'transfer', trade_no: '', remark: '' }
  orders.value = []
  dialog.value = true
  ordersLoading.value = true
  try {
    orders.value = await get(`/admin/finance/receivables/${row.customer_id}/orders`)
    await nextTick()
    tableRef.value?.toggleAllSelection()
  } finally {
    ordersLoading.value = false
  }
}

async function settle() {
  await ElMessageBox.confirm(
    `确认已收到 ${current.value.customer} ¥${money(selectedAmount.value)}，核销 ${selected.value.length} 个订单？`,
    '收款核销',
    { confirmButtonText: '确认收款', cancelButtonText: '取消' },
  )
  saving.value = true
  try {
    await post('/admin/finance/settle', { order_ids: selected.value.map((o) => o.id), ...form.value })
    ElMessage.success('已核销')
    dialog.value = false
    load()
    emit('changed')
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<style scoped lang="scss">
.small {
  font-size: 12px;
}

.name {
  font-weight: 600;
}

.sum {
  font-size: 13px;
  color: var(--label-2);
}

.sum b {
  margin-left: 4px;
  font-size: 16px;
  color: #1c1c1e;
}

.overdue {
  color: #ff3b30;
}

.settle-form {
  margin-top: 18px;
}

.big {
  margin-right: 8px;
  font-size: 20px;
}
</style>
