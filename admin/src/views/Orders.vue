<template>
  <div class="fade-in">
    <div class="page-head">
      <div>
        <h1 class="page-title">订单管理</h1>
        <div class="page-sub">共 {{ total }} 个订单</div>
      </div>
      <el-button icon="Download" @click="exportCsv">导出 Excel</el-button>
    </div>

    <div class="card">
      <div class="toolbar">
        <el-segmented v-model="q.status" :options="statusOptions" @change="search" />
      </div>
      <div class="toolbar">
        <el-input v-model="q.keyword" placeholder="订单号 / 客户 / 收货人 / 电话" prefix-icon="Search" clearable style="width: 260px" @change="search" />
        <el-select v-model="q.pay_status" placeholder="支付状态" clearable style="width: 140px" @change="search">
          <el-option v-for="(v, k) in PAY_STATUS_TEXT" :key="k" :label="v" :value="k" />
        </el-select>
        <el-date-picker
          v-model="dateRange"
          type="daterange"
          value-format="YYYY-MM-DD"
          start-placeholder="下单开始"
          end-placeholder="结束"
          style="width: 260px"
          @change="search"
        />
        <span class="spacer" />
        <el-button text icon="RefreshLeft" @click="reset">重置</el-button>
      </div>

      <!-- 批量操作 -->
      <transition name="slide">
        <div v-if="selection.length" class="batch">
          <span>已选 <b>{{ selection.length }}</b> 个订单</span>
          <el-button size="small" @click="batch('start_produce')">批量开始生产</el-button>
          <el-button size="small" @click="batch('finish_produce')">批量完成生产</el-button>
          <el-button size="small" type="primary" icon="Van" @click="openShip(selection.map((o) => o.id))">生成发货单</el-button>
        </div>
      </transition>

      <el-table v-loading="loading" :data="rows" row-key="id" @selection-change="(v) => (selection = v)" @row-click="(r) => openDetail(r.id)">
        <el-table-column type="selection" width="42" />
        <el-table-column label="订单号" width="180">
          <template #default="{ row }">
            <div class="mono">{{ row.order_no }}</div>
            <div class="muted small">{{ row.created_at }}</div>
          </template>
        </el-table-column>
        <el-table-column label="客户" min-width="160">
          <template #default="{ row }">
            <div class="ellipsis">{{ row.customer }}</div>
            <div class="muted small">{{ row.contact_name }} {{ row.contact_phone }}</div>
          </template>
        </el-table-column>
        <el-table-column label="商品" min-width="180">
          <template #default="{ row }">
            <div class="ellipsis">{{ row.items.map((i) => `${i.name}×${i.qty}`).join('，') }}</div>
            <div class="muted small">共 {{ row.item_count }} 件</div>
          </template>
        </el-table-column>
        <el-table-column label="金额" width="110" align="right">
          <template #default="{ row }"><span class="money">¥{{ money(row.total_amount) }}</span></template>
        </el-table-column>
        <el-table-column label="支付" width="130">
          <template #default="{ row }">
            <div class="small">{{ row.pay_method_text }}</div>
            <el-tag size="small" :type="PAY_STATUS_TYPE[row.pay_status]" round>{{ row.pay_status_text }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90" align="center">
          <template #default="{ row }"><el-tag :type="orderStatusType(row.status)">{{ row.status_text }}</el-tag></template>
        </el-table-column>
        <el-table-column label="期望送达" width="130">
          <template #default="{ row }">
            <div>{{ row.expected_date }}</div>
            <div class="muted small ellipsis">{{ row.expected_slot }}</div>
          </template>
        </el-table-column>
        <el-table-column label="" width="70" align="center">
          <template #default="{ row }">
            <el-button text type="primary" @click.stop="openDetail(row.id)">详情</el-button>
          </template>
        </el-table-column>
        <template #empty><el-empty description="没有符合条件的订单" /></template>
      </el-table>

      <el-pagination
        v-model:current-page="q.page"
        v-model:page-size="q.size"
        :total="total"
        :page-sizes="[20, 50, 100]"
        layout="total, sizes, prev, pager, next"
        background
        @current-change="load"
        @size-change="search"
      />
    </div>

    <OrderDrawer ref="drawerRef" v-model="drawer" :order-id="currentId" @changed="onChanged" @ship="openShip" />
    <ShipmentDialog v-model="shipDialog" :preselect="shipPreselect" @created="onChanged" />
  </div>
</template>

<script setup>
import { inject, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { get, openWithToken, post } from '@/api'
import OrderDrawer from '@/components/OrderDrawer.vue'
import ShipmentDialog from '@/components/ShipmentDialog.vue'
import { ORDER_STATUS, PAY_STATUS_TYPE, money, orderStatusType } from '@/utils'

const route = useRoute()
const refreshBadges = inject('refreshBadges', () => {})

const PAY_STATUS_TEXT = { unpaid: '未支付', reviewing: '凭证待审核', paid: '已支付', monthly: '月结', refunding: '退款中', refunded: '已退款' }
const statusOptions = [{ label: '全部', value: '' }, ...ORDER_STATUS.map((s) => ({ label: s.label, value: s.value }))]

const q = reactive({ status: '', keyword: '', pay_status: '', page: 1, size: 20 })
const dateRange = ref(null)
const rows = ref([])
const total = ref(0)
const loading = ref(false)
const selection = ref([])
const drawer = ref(false)
const currentId = ref(0)
const shipDialog = ref(false)
const shipPreselect = ref([])
const drawerRef = ref()

function params() {
  return { ...q, date_from: dateRange.value?.[0] || '', date_to: dateRange.value?.[1] || '' }
}

async function load() {
  loading.value = true
  try {
    const res = await get('/admin/orders', params())
    rows.value = res.items
    total.value = res.total
  } finally {
    loading.value = false
  }
}

function search() {
  q.page = 1
  load()
}

function reset() {
  Object.assign(q, { status: '', keyword: '', pay_status: '', page: 1 })
  dateRange.value = null
  load()
}

function openDetail(id) {
  currentId.value = id
  drawer.value = true
}

function openShip(ids) {
  shipPreselect.value = ids
  shipDialog.value = true
}

function onChanged() {
  load()
  refreshBadges()
  if (drawer.value) drawerRef.value?.reload()
}

async function batch(action) {
  const r = await post('/admin/orders/batch-action', { order_ids: selection.value.map((o) => o.id), action })
  ElMessage.success(r.skipped ? `已处理 ${r.done} 个，${r.skipped} 个状态不符已跳过` : `已处理 ${r.done} 个订单`)
  onChanged()
}

function exportCsv() {
  const { page, size, ...rest } = params()
  openWithToken('/admin/orders-export', rest)
}

onMounted(() => {
  const { status, pay_status, open } = route.query
  if (status) q.status = status
  if (pay_status) q.pay_status = pay_status
  load()
  if (open) openDetail(Number(open))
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

.batch {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
  padding: 10px 14px;
  border-radius: 12px;
  background: #fff4e6;
  color: #c46a00;
}

.batch .el-button {
  margin: 0;
}

.slide-enter-active,
.slide-leave-active {
  transition: all 0.25s var(--ease);
}

.slide-enter-from,
.slide-leave-to {
  opacity: 0;
  transform: translateY(-6px);
}

:deep(.el-table__row) {
  cursor: pointer;
}
</style>
