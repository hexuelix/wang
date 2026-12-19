<template>
  <div>
    <div class="toolbar">
      <el-select
        :model-value="customer?.id"
        filterable
        remote
        :remote-method="searchCustomers"
        :loading="searching"
        placeholder="输入客户名称 / 电话搜索"
        style="width: 280px"
        @change="pick"
        @visible-change="(v) => v && !options.length && searchCustomers('')"
      >
        <el-option v-for="c in options" :key="c.id" :label="c.name" :value="c.id">
          <span>{{ c.name }}</span>
          <span class="muted opt-sub">{{ c.phone }}<template v-if="c.monthly_credit"> · 月结</template></span>
        </el-option>
      </el-select>
      <span class="muted small">对账期间为右上角选择的日期，可用快捷项切换日 / 周 / 月</span>
      <span class="spacer" />
      <el-button icon="Printer" :disabled="!data" @click="open('/admin/finance/statement-print')">打印对账单</el-button>
      <el-button icon="Download" :disabled="!data" @click="open('/admin/finance/statement-export')">导出 Excel</el-button>
    </div>

    <el-empty v-if="!customer" description="请选择客户" />
    <div v-else v-loading="loading">
      <template v-if="data">
        <div class="summary">
          <div class="cell">
            <div class="label">此前未结</div>
            <div class="value money">¥{{ money(data.opening) }}</div>
          </div>
          <div class="cell">
            <div class="label">本期订单</div>
            <div class="value money">¥{{ money(data.amount) }}</div>
            <div class="muted small">{{ data.order_count }} 单 · {{ data.item_count }} 件</div>
          </div>
          <div class="cell">
            <div class="label">本期已付</div>
            <div class="value money">¥{{ money(data.paid) }}</div>
          </div>
          <div class="cell">
            <div class="label">本期未付</div>
            <div class="value money" :class="{ warn: data.unpaid }">¥{{ money(data.unpaid) }}</div>
          </div>
          <div class="cell strong">
            <div class="label">累计应付</div>
            <div class="value money" :class="{ warn: data.closing }">¥{{ money(data.closing) }}</div>
            <div class="muted small">{{ data.customer.monthly_credit ? '月结客户' : '现结客户' }}</div>
          </div>
        </div>

        <el-table :data="data.orders">
          <el-table-column label="订单号" width="190">
            <template #default="{ row }">
              <el-button link type="primary" class="mono" @click="emit('order', row.id)">{{ row.order_no }}</el-button>
              <div class="muted small">{{ row.created_at }}</div>
            </template>
          </el-table-column>
          <el-table-column label="商品" min-width="220">
            <template #default="{ row }">
              <div class="ellipsis">{{ row.items.map((i) => `${i.name}×${i.qty}${i.unit}`).join('，') }}</div>
            </template>
          </el-table-column>
          <el-table-column prop="status_text" label="状态" width="80" />
          <el-table-column label="支付" width="120">
            <template #default="{ row }">
              <div class="small">{{ row.pay_method_text }}</div>
              <div class="muted small">{{ row.pay_status_text }}</div>
            </template>
          </el-table-column>
          <el-table-column label="金额" width="110" align="right">
            <template #default="{ row }"><span class="money">¥{{ money(row.amount) }}</span></template>
          </el-table-column>
          <el-table-column label="已付" width="110" align="right">
            <template #default="{ row }"><span class="money">¥{{ money(row.paid) }}</span></template>
          </el-table-column>
          <el-table-column label="未付" width="110" align="right">
            <template #default="{ row }">
              <span class="money" :class="{ warn: row.unpaid }">¥{{ money(row.unpaid) }}</span>
            </template>
          </el-table-column>
          <template #empty><el-empty description="本期没有订单" /></template>
        </el-table>
      </template>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref, watch } from 'vue'
import { get, openWithToken } from '@/api'
import { money } from '@/utils'

const props = defineProps({
  period: { type: Array, required: true },
  customer: { type: Object, default: null },
})
const emit = defineEmits(['order', 'update:customer'])

const options = ref([])
const searching = ref(false)
const data = ref(null)
const loading = ref(false)

async function searchCustomers(keyword) {
  searching.value = true
  try {
    const res = await get('/admin/customers', { keyword, size: 30 })
    options.value = res.items.map((c) => ({ id: c.id, name: c.company || c.nickname || c.phone, phone: c.phone, monthly_credit: c.monthly_credit }))
  } finally {
    searching.value = false
  }
}

function pick(id) {
  const c = options.value.find((x) => x.id === id)
  emit('update:customer', c ? { id: c.id, name: c.name } : null)
}

const params = () => ({ customer_id: props.customer.id, date_from: props.period[0], date_to: props.period[1] })

async function load() {
  if (!props.customer) return
  loading.value = true
  try {
    data.value = await get('/admin/finance/statement', params())
  } finally {
    loading.value = false
  }
}

const open = (path) => openWithToken(path, params())

watch(() => [props.customer, props.period], load)
onMounted(() => {
  // 从应收账款跳转过来时，下拉框里先放入该客户，才能显示名称
  if (props.customer) options.value = [{ ...props.customer, phone: '' }]
  load()
})
</script>

<style scoped lang="scss">
.small {
  font-size: 12px;
}

.ellipsis {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.opt-sub {
  float: right;
  margin-left: 12px;
  font-size: 12px;
}

.summary {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 12px;
  margin-bottom: 16px;
}

.cell {
  padding: 14px 16px;
  border-radius: 12px;
  background: #f7f7f9;
}

.cell.strong {
  background: #fff4e6;
}

.label {
  font-size: 12px;
  color: var(--label-2);
}

.value {
  margin-top: 4px;
  font-size: 20px;
}

.warn {
  color: #ff3b30;
}
</style>
