<template>
  <div>
    <div class="toolbar">
      <el-radio-group v-model="group" @change="load">
        <el-radio-button value="day">按日</el-radio-button>
        <el-radio-button value="product">按商品</el-radio-button>
        <el-radio-button value="customer">按客户</el-radio-button>
      </el-radio-group>
      <span class="muted small">按下单日期统计</span>
      <span class="spacer" />
      <el-button icon="Download" @click="exportCsv">导出销售报表</el-button>
    </div>

    <el-table v-loading="loading" :data="rows" show-summary :summary-method="summary">
      <el-table-column v-if="group === 'day'" prop="date" label="日期" min-width="140" />
      <template v-else-if="group === 'product'">
        <el-table-column label="商品" min-width="200">
          <template #default="{ row }">{{ row.name }} <span class="muted small">{{ row.spec }}</span></template>
        </el-table-column>
      </template>
      <el-table-column v-else prop="customer" label="客户" min-width="200" show-overflow-tooltip />
      <el-table-column prop="order_count" label="订单数" width="100" align="right" />
      <el-table-column :label="group === 'product' ? '数量' : '件数'" width="110" align="right">
        <template #default="{ row }">{{ row.qty }}<span v-if="row.unit" class="muted"> {{ row.unit }}</span></template>
      </el-table-column>
      <el-table-column label="销售额" width="140" align="right">
        <template #default="{ row }"><span class="money">¥{{ money(row.amount) }}</span></template>
      </el-table-column>
      <template v-if="group !== 'product'">
        <el-table-column label="已收" width="130" align="right">
          <template #default="{ row }"><span class="money">¥{{ money(row.paid) }}</span></template>
        </el-table-column>
        <el-table-column label="未收" width="130" align="right">
          <template #default="{ row }"><span class="money" :class="{ warn: row.unpaid }">¥{{ money(row.unpaid) }}</span></template>
        </el-table-column>
      </template>
      <template #empty><el-empty description="本期没有订单" /></template>
    </el-table>
  </div>
</template>

<script setup>
import { onMounted, ref, watch } from 'vue'
import { get, openWithToken } from '@/api'
import { money } from '@/utils'

const props = defineProps({ period: { type: Array, required: true } })

const group = ref('day')
const rows = ref([])
const totals = ref({})
const loading = ref(false)

const params = () => ({ group: group.value, date_from: props.period[0], date_to: props.period[1] })

async function load() {
  loading.value = true
  try {
    const res = await get('/admin/finance/sales', params())
    rows.value = res.items
    totals.value = res.totals
  } finally {
    loading.value = false
  }
}

// 合计按订单算：按商品分组时同一订单会出现在多行
function summary() {
  const t = totals.value
  const cols = ['合计', t.order_count, group.value === 'product' ? '' : t.qty, `¥${money(t.amount)}`]
  if (group.value !== 'product') cols.push(`¥${money(t.paid)}`, `¥${money(t.unpaid)}`)
  return cols
}

const exportCsv = () => openWithToken('/admin/finance/sales-export', params())

watch(() => props.period, load)
onMounted(load)
</script>

<style scoped lang="scss">
.small {
  font-size: 12px;
}

.warn {
  color: #ff3b30;
}
</style>
