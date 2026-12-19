<template>
  <div class="fade-in">
    <div class="page-head">
      <div>
        <h1 class="page-title">财务对账</h1>
        <div class="page-sub">收款流水、应收账款、客户对账单、销售报表和微信支付账单核对；统计不含待支付和已取消的订单</div>
      </div>
      <el-date-picker
        v-model="period"
        type="daterange"
        value-format="YYYY-MM-DD"
        start-placeholder="开始日期"
        end-placeholder="结束日期"
        :shortcuts="PERIOD_SHORTCUTS"
        :clearable="false"
        style="width: 280px"
      />
    </div>

    <div class="stats">
      <div class="stat">
        <div class="stat-label">本期净收款</div>
        <div class="stat-value money">¥{{ money(ov.net) }}</div>
        <div class="stat-sub">收款 ¥{{ money(ov.income) }} · 退款 ¥{{ money(-ov.refund) }}</div>
      </div>
      <div class="stat">
        <div class="stat-label">本期销售额</div>
        <div class="stat-value money">¥{{ money(ov.sales_amount) }}</div>
        <div class="stat-sub">{{ ov.sales_count || 0 }} 个订单</div>
      </div>
      <div class="stat clickable" @click="tab = 'receivables'">
        <div class="stat-label">应收账款（月结未结）</div>
        <div class="stat-value money" :class="{ warn: ov.receivable_amount }">¥{{ money(ov.receivable_amount) }}</div>
        <div class="stat-sub">{{ ov.receivable_count || 0 }} 个订单</div>
      </div>
      <div class="stat clickable" @click="goOrders">
        <div class="stat-label">待处理</div>
        <div class="stat-value" :class="{ warn: ov.reviewing || ov.refunding }">{{ (ov.reviewing || 0) + (ov.refunding || 0) }}<span class="unit">笔</span></div>
        <div class="stat-sub">凭证待核销 {{ ov.reviewing || 0 }} · 待退款 {{ ov.refunding || 0 }}</div>
      </div>
    </div>

    <div class="card">
      <div class="toolbar">
        <el-segmented v-model="tab" :options="TABS" />
      </div>
      <PaymentsTab v-if="tab === 'payments'" :period="period" @order="openOrder" />
      <ReceivablesTab v-else-if="tab === 'receivables'" @order="openOrder" @statement="openStatement" @changed="loadOverview" />
      <StatementTab v-else-if="tab === 'statement'" v-model:customer="statementCustomer" :period="period" @order="openOrder" />
      <SalesTab v-else-if="tab === 'sales'" :period="period" />
      <WechatBillTab v-else @order="openOrder" />
    </div>

    <OrderDrawer v-model="drawer" :order-id="orderId" @changed="loadOverview" />
  </div>
</template>

<script setup>
import { onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { get } from '@/api'
import OrderDrawer from '@/components/OrderDrawer.vue'
import { PERIOD_SHORTCUTS, dateStr, money } from '@/utils'
import PaymentsTab from './finance/PaymentsTab.vue'
import ReceivablesTab from './finance/ReceivablesTab.vue'
import SalesTab from './finance/SalesTab.vue'
import StatementTab from './finance/StatementTab.vue'
import WechatBillTab from './finance/WechatBillTab.vue'

const TABS = [
  { label: '收款流水', value: 'payments' },
  { label: '应收账款', value: 'receivables' },
  { label: '客户对账单', value: 'statement' },
  { label: '销售报表', value: 'sales' },
  { label: '微信对账', value: 'wechat' },
]

const router = useRouter()
const now = new Date()
const period = ref([dateStr(new Date(now.getFullYear(), now.getMonth(), 1)), dateStr(now)])
const tab = ref('payments')
const ov = ref({})
const drawer = ref(false)
const orderId = ref(0)
const statementCustomer = ref(null)

async function loadOverview() {
  ov.value = await get('/admin/finance/overview', { date_from: period.value[0], date_to: period.value[1] })
}

function openOrder(id) {
  orderId.value = id
  drawer.value = true
}

function openStatement(customer) {
  statementCustomer.value = customer
  tab.value = 'statement'
}

function goOrders() {
  router.push({ path: '/orders', query: { pay_status: ov.value.refunding && !ov.value.reviewing ? 'refunding' : 'reviewing' } })
}

watch(period, loadOverview)
onMounted(loadOverview)
</script>

<style scoped lang="scss">
.stats {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 16px;
}

.stat {
  padding: 18px 20px;
  border-radius: 14px;
  background: #fff;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
}

.stat.clickable {
  cursor: pointer;
}

.stat-label {
  font-size: 13px;
  color: var(--label-2);
}

.stat-value {
  margin-top: 6px;
  font-size: 26px;
  font-weight: 700;
}

.stat-value.warn {
  color: #ff3b30;
}

.stat-value .unit {
  margin-left: 4px;
  font-size: 13px;
  font-weight: 400;
  color: var(--label-2);
}

.stat-sub {
  margin-top: 4px;
  font-size: 12px;
  color: var(--label-2);
}
</style>
