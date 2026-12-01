<template>
  <el-drawer append-to-body :model-value="modelValue" size="560px" :title="o ? `订单 ${o.order_no}` : '订单详情'" @update:model-value="close">
    <div v-if="o" v-loading="loading">
      <div class="status-row">
        <el-tag :type="orderStatusType(o.status)" size="large" effect="dark" round>{{ o.status_text }}</el-tag>
        <el-tag :type="PAY_STATUS_TYPE[o.pay_status]" size="large" round>{{ o.pay_method_text }} · {{ o.pay_status_text }}</el-tag>
        <span class="spacer" />
        <span class="money total">¥{{ money(o.total_amount) }}</span>
      </div>

      <!-- 操作 -->
      <div v-if="actions.length" class="actions">
        <el-button
          v-for="a in actions"
          :key="a.key"
          :type="a.type"
          :plain="a.plain"
          :icon="a.icon"
          @click="doAction(a)"
        >
          {{ a.label }}
        </el-button>
      </div>

      <!-- 转账凭证 -->
      <template v-if="transfers.length">
        <div class="section-label">转账凭证</div>
        <div class="vouchers">
          <div v-for="(p, i) in transfers" :key="i" class="voucher">
            <el-image :src="p.voucher" :preview-src-list="[p.voucher]" fit="cover" class="voucher-img" preview-teleported />
            <div>
              <el-tag size="small" :type="{ pending: 'warning', success: 'success', rejected: 'danger' }[p.status]">
                {{ { pending: '待审核', success: '已核销', rejected: '已驳回' }[p.status] }}
              </el-tag>
              <div class="muted small">{{ p.time }}</div>
              <div v-if="p.remark" class="small">{{ p.remark }}</div>
            </div>
          </div>
        </div>
      </template>

      <div class="section-label">客户与收货</div>
      <div class="kv">
        <div class="kv-row"><span class="k">客户</span><span class="v">{{ o.customer }}</span></div>
        <div class="kv-row"><span class="k">收货人</span><span class="v">{{ o.contact_name }} · {{ o.contact_phone }}</span></div>
        <div class="kv-row"><span class="k">地址</span><span class="v">{{ o.address }}</span></div>
        <div class="kv-row"><span class="k">期望送达</span><span class="v">{{ o.expected_date }} {{ o.expected_slot }}</span></div>
        <div v-if="o.remark" class="kv-row"><span class="k">备注</span><span class="v remark">{{ o.remark }}</span></div>
        <div v-if="o.cancel_reason" class="kv-row"><span class="k">取消原因</span><span class="v">{{ o.cancel_reason }}</span></div>
      </div>

      <div class="section-label">商品（{{ o.item_count }} 件）</div>
      <el-table :data="o.items" size="small" class="items">
        <el-table-column label="商品" min-width="140">
          <template #default="{ row }">{{ row.name }} <span class="muted">{{ row.spec }}</span></template>
        </el-table-column>
        <el-table-column label="单价" width="90" align="right"><template #default="{ row }">¥{{ money(row.price) }}</template></el-table-column>
        <el-table-column label="数量" width="80" align="right"><template #default="{ row }">{{ row.qty }}{{ row.unit }}</template></el-table-column>
        <el-table-column label="小计" width="100" align="right">
          <template #default="{ row }"><span class="money">¥{{ money(row.amount) }}</span></template>
        </el-table-column>
      </el-table>

      <template v-if="o.shipment">
        <div class="section-label">物流</div>
        <div class="kv">
          <div class="kv-row"><span class="k">发货单</span><span class="v mono">{{ o.shipment.shipment_no }}</span></div>
          <div class="kv-row">
            <span class="k">状态</span>
            <span class="v"><el-tag size="small" :type="shipStatusType(o.shipment.status)">{{ o.shipment.status_text }}</el-tag> {{ o.shipment.mode_text }}</span>
          </div>
          <div class="kv-row">
            <span class="k">司机</span>
            <span class="v">{{ o.shipment.driver_name || '等待扫码接单' }} {{ o.shipment.driver_phone }} {{ o.shipment.plate_no }}</span>
          </div>
        </div>
        <el-timeline class="timeline">
          <el-timeline-item
            v-for="(t, i) in o.shipment.tracks"
            :key="i"
            :timestamp="t.time"
            :type="i === 0 ? 'primary' : ''"
            :hollow="i !== 0"
          >
            {{ t.text }}
          </el-timeline-item>
        </el-timeline>
      </template>

      <template v-if="o.sign.type || o.sign.customer_sign">
        <div class="section-label">签收凭证</div>
        <div class="kv">
          <div class="kv-row"><span class="k">方式</span><span class="v">{{ o.sign.type === 'paper' ? '纸质签收单' : o.sign.type === 'electronic' ? '电子签名' : '客户已签字，待司机确认' }}</span></div>
          <div v-if="o.sign.signer_name" class="kv-row"><span class="k">签收人</span><span class="v">{{ o.sign.signer_name }}</span></div>
          <div v-if="o.completed_at" class="kv-row"><span class="k">签收时间</span><span class="v">{{ o.completed_at }}</span></div>
        </div>
        <div class="proofs">
          <div v-for="(src, i) in o.sign.photos" :key="'p' + i" class="proof">
            <el-image :src="src" :preview-src-list="o.sign.photos" :initial-index="i" fit="cover" preview-teleported />
            <span>签收单 {{ i + 1 }}</span>
          </div>
          <div v-if="o.sign.customer_sign" class="proof sig">
            <el-image :src="o.sign.customer_sign" :preview-src-list="[o.sign.customer_sign]" fit="contain" preview-teleported />
            <span>收货人签名</span>
          </div>
          <div v-if="o.sign.driver_sign" class="proof sig">
            <el-image :src="o.sign.driver_sign" :preview-src-list="[o.sign.driver_sign]" fit="contain" preview-teleported />
            <span>司机签名</span>
          </div>
        </div>
      </template>

      <div class="section-label">时间</div>
      <div class="kv">
        <div class="kv-row"><span class="k">下单</span><span class="v">{{ o.created_at }}</span></div>
        <div v-if="o.paid_at" class="kv-row"><span class="k">付款</span><span class="v">{{ o.paid_at }}</span></div>
        <div v-if="o.shipped_at" class="kv-row"><span class="k">发车</span><span class="v">{{ o.shipped_at }}</span></div>
        <div v-if="o.completed_at" class="kv-row"><span class="k">完成</span><span class="v">{{ o.completed_at }}</span></div>
        <div v-if="o.cancelled_at" class="kv-row"><span class="k">取消</span><span class="v">{{ o.cancelled_at }}</span></div>
      </div>
    </div>
  </el-drawer>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { get, post } from '@/api'
import { PAY_STATUS_TYPE, money, orderStatusType, shipStatusType } from '@/utils'

const props = defineProps({ modelValue: Boolean, orderId: Number })
const emit = defineEmits(['update:modelValue', 'changed', 'ship'])

const o = ref(null)
const loading = ref(false)

watch(
  () => [props.modelValue, props.orderId],
  async ([open, id]) => {
    if (!open || !id) return
    loading.value = true
    try {
      o.value = await get(`/admin/orders/${id}`)
    } finally {
      loading.value = false
    }
  },
  { immediate: true },
)

const transfers = computed(() => (o.value?.payments || []).filter((p) => p.method === 'transfer' && p.voucher))

const actions = computed(() => {
  const x = o.value
  if (!x) return []
  const list = []
  if (x.pay_status === 'reviewing') {
    list.push({ key: 'confirm_payment', label: '核销转账，确认收款', type: 'success', icon: 'Check' })
    list.push({ key: 'reject_payment', label: '驳回凭证', type: 'danger', plain: true, icon: 'Close' })
  }
  if (x.status === 'pending_produce') list.push({ key: 'start_produce', label: '开始生产', type: 'primary', icon: 'VideoPlay' })
  if (['pending_produce', 'producing'].includes(x.status)) {
    list.push({ key: 'finish_produce', label: '生产完成', type: 'primary', plain: x.status === 'pending_produce', icon: 'CircleCheck' })
  }
  if (['pending_produce', 'producing', 'pending_ship'].includes(x.status) && !x.shipment_id) {
    list.push({ key: 'ship', label: '生成发货单', type: 'primary', plain: true, icon: 'Van' })
  }
  if (x.pay_status === 'refunding') list.push({ key: 'refunded', label: '已退款', type: 'warning', icon: 'RefreshLeft' })
  return list
})

const CONFIRM = {
  confirm_payment: '确认已收到该笔转账？确认后订单进入待生产。',
  refunded: '确认款项已原路退回给客户？',
}

async function doAction(a) {
  if (a.key === 'ship') return emit('ship', [o.value.id])
  let remark = ''
  if (a.key === 'reject_payment') {
    const r = await ElMessageBox.prompt('驳回原因会展示给客户', '驳回凭证', {
      inputPlaceholder: '如：金额不符 / 凭证不清晰',
      confirmButtonText: '驳回',
      cancelButtonText: '取消',
    })
    remark = r.value || ''
  } else if (CONFIRM[a.key]) {
    await ElMessageBox.confirm(CONFIRM[a.key], a.label, { confirmButtonText: '确定', cancelButtonText: '取消' })
  }
  o.value = await post(`/admin/orders/${o.value.id}/action`, { action: a.key, remark })
  ElMessage.success('操作成功')
  emit('changed')
}

async function reload() {
  if (o.value) o.value = await get(`/admin/orders/${o.value.id}`)
}

function close(v) {
  emit('update:modelValue', v)
}

defineExpose({ reload })
</script>

<style scoped lang="scss">
.status-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.spacer {
  flex: 1;
}

.total {
  font-size: 24px;
}

.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 16px;
  padding: 14px;
  border-radius: 12px;
  background: #fff8ee;
}

.actions .el-button {
  margin: 0;
}

.remark {
  color: #c46a00;
}

.small {
  font-size: 12px;
}

.vouchers {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.voucher {
  display: flex;
  gap: 12px;
  align-items: flex-start;
}

.voucher-img {
  width: 96px;
  height: 96px;
  border-radius: 10px;
  background: #f2f2f7;
}

.items {
  border-radius: 12px;
  overflow: hidden;
}

.timeline {
  margin-top: 16px;
  padding-left: 4px;
}

.proofs {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 12px;
}

.proof {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--label-2);
}

.proof .el-image {
  width: 112px;
  height: 112px;
  border-radius: 10px;
  background: #f2f2f7;
}

.proof.sig .el-image {
  width: 180px;
  background: #fff;
  border: 1px solid var(--separator);
}
</style>
