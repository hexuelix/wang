<template>
  <div>
    <div class="toolbar">
      <el-select v-model="q.kind" placeholder="收款和退款" clearable style="width: 130px" @change="load(1)">
        <el-option label="收款" value="income" />
        <el-option label="退款" value="refund" />
      </el-select>
      <el-select v-model="q.method" placeholder="全部方式" clearable style="width: 130px" @change="load(1)">
        <el-option v-for="m in PAYMENT_METHODS" :key="m.value" :label="m.label" :value="m.value" />
      </el-select>
      <el-input v-model="q.keyword" placeholder="订单号 / 交易单号 / 客户" prefix-icon="Search" clearable style="width: 240px" @change="load(1)" />
      <span class="spacer" />
      <span class="sum">
        收款 <b class="money">¥{{ money(sum.income) }}</b>
        退款 <b class="money minus">¥{{ money(-sum.refund) }}</b>
        净额 <b class="money">¥{{ money(sum.net) }}</b>
      </span>
      <el-button icon="Download" @click="exportCsv">导出收款报表</el-button>
    </div>

    <el-table v-loading="loading" :data="rows">
      <el-table-column prop="time" label="到账时间" width="150" />
      <el-table-column label="类型" width="80" align="center">
        <template #default="{ row }">
          <el-tag size="small" :type="row.kind === 'refund' ? 'warning' : 'success'">{{ row.kind === 'refund' ? '退款' : '收款' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="method_text" label="方式" width="100" />
      <el-table-column label="金额" width="120" align="right">
        <template #default="{ row }">
          <span class="money" :class="{ minus: row.amount < 0 }">{{ row.amount < 0 ? '-' : '' }}¥{{ money(Math.abs(row.amount)) }}</span>
        </template>
      </el-table-column>
      <el-table-column label="订单" width="190">
        <template #default="{ row }">
          <el-button link type="primary" class="mono" @click="emit('order', row.order_id)">{{ row.order_no }}</el-button>
          <div class="muted small">{{ row.order_pay_method_text }}</div>
        </template>
      </el-table-column>
      <el-table-column prop="customer" label="客户" min-width="150" show-overflow-tooltip />
      <el-table-column label="交易单号 / 流水号" min-width="190" show-overflow-tooltip>
        <template #default="{ row }"><span class="mono">{{ row.trade_no || '—' }}</span></template>
      </el-table-column>
      <el-table-column label="经手人" width="100">
        <template #default="{ row }">{{ row.operator || (row.method === 'wechat' ? '系统' : '—') }}</template>
      </el-table-column>
      <el-table-column prop="remark" label="备注" min-width="140" show-overflow-tooltip />
      <template #empty><el-empty description="本期没有收款记录" /></template>
    </el-table>

    <el-pagination
      v-model:current-page="q.page"
      v-model:page-size="q.size"
      :total="total"
      :page-sizes="[20, 50, 100]"
      layout="total, sizes, prev, pager, next"
      background
      @current-change="load()"
      @size-change="load(1)"
    />
  </div>
</template>

<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { get, openWithToken } from '@/api'
import { PAYMENT_METHODS, money } from '@/utils'

const props = defineProps({ period: { type: Array, required: true } })
const emit = defineEmits(['order'])

const q = reactive({ kind: '', method: '', keyword: '', page: 1, size: 20 })
const rows = ref([])
const total = ref(0)
const sum = ref({})
const loading = ref(false)

const filters = () => ({ kind: q.kind, method: q.method, keyword: q.keyword, date_from: props.period[0], date_to: props.period[1] })

async function load(page) {
  if (page) q.page = page
  loading.value = true
  try {
    const res = await get('/admin/finance/payments', { ...filters(), page: q.page, size: q.size })
    rows.value = res.items
    total.value = res.total
    sum.value = res
  } finally {
    loading.value = false
  }
}

const exportCsv = () => openWithToken('/admin/finance/payments-export', filters())

watch(() => props.period, () => load(1))
onMounted(load)
</script>

<style scoped lang="scss">
.small {
  font-size: 12px;
}

.sum {
  font-size: 13px;
  color: var(--label-2);
}

.sum b {
  margin: 0 12px 0 4px;
  color: #1c1c1e;
}

.minus,
.sum b.minus {
  color: #ff3b30;
}
</style>
