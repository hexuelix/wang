<template>
  <el-dialog append-to-body :model-value="modelValue" title="生成发货单" width="640px" @update:model-value="(v) => emit('update:modelValue', v)" @open="onOpen">
    <div class="section-label first">选择订单（可按区域合并多个订单装一车）</div>
    <el-table
      ref="tableRef"
      v-loading="loading"
      :data="candidates"
      size="small"
      max-height="280"
      row-key="id"
      @selection-change="(rows) => (selected = rows.map((r) => r.id))"
    >
      <el-table-column type="selection" width="40" />
      <el-table-column label="收货人" min-width="110">
        <template #default="{ row }">{{ row.contact_name }}<div class="muted small">{{ row.customer }}</div></template>
      </el-table-column>
      <el-table-column prop="address" label="地址" min-width="200" show-overflow-tooltip />
      <el-table-column label="件数" width="60" align="right"><template #default="{ row }">{{ row.item_count }}</template></el-table-column>
      <el-table-column label="状态" width="80">
        <template #default="{ row }"><el-tag size="small" :type="orderStatusType(row.status)">{{ row.status_text }}</el-tag></template>
      </el-table-column>
    </el-table>

    <el-form label-width="80px" class="form">
      <el-form-item label="配送方式">
        <el-radio-group v-model="form.mode">
          <el-radio-button v-for="m in SHIP_MODES" :key="m.value" :value="m.value">{{ m.label }}</el-radio-button>
        </el-radio-group>
      </el-form-item>
      <el-row :gutter="12">
        <el-col :span="12">
          <el-form-item label="预计到达"><el-input v-model="form.eta" placeholder="如 明早 7:00 前" /></el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="运费(元)"><el-input-number v-model="form.freight" :min="0" :precision="2" controls-position="right" style="width: 100%" /></el-form-item>
        </el-col>
      </el-row>
      <el-form-item label="备注"><el-input v-model="form.remark" placeholder="选填" /></el-form-item>
      <div class="hint">
        <el-icon><InfoFilled /></el-icon>
        司机信息无需填写：司机用微信扫送货单上的小程序码接单时会自动登记姓名、电话和车牌。
      </div>
    </el-form>

    <template #footer>
      <el-button @click="emit('update:modelValue', false)">取消</el-button>
      <el-button type="primary" :disabled="!selected.length" :loading="saving" @click="submit">
        生成发货单（{{ selected.length }} 个订单）
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { nextTick, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { get, openWithToken, post } from '@/api'
import { SHIP_MODES, orderStatusType, toCent } from '@/utils'

const props = defineProps({ modelValue: Boolean, preselect: { type: Array, default: () => [] } })
const emit = defineEmits(['update:modelValue', 'created'])

const tableRef = ref()
const candidates = ref([])
const selected = ref([])
const loading = ref(false)
const saving = ref(false)
const form = reactive({ mode: 'own', eta: '', freight: 0, remark: '' })

async function onOpen() {
  loading.value = true
  Object.assign(form, { mode: 'own', eta: '', freight: 0, remark: '' })
  try {
    const res = await get('/admin/orders', { status: 'pending_ship,producing,pending_produce', size: 100 })
    // 待发货在前，已在其他发货单上的订单排除
    const order = { pending_ship: 0, producing: 1, pending_produce: 2 }
    candidates.value = res.items.filter((o) => !o.shipment_id).sort((a, b) => order[a.status] - order[b.status])
    await nextTick()
    candidates.value.forEach((row) => props.preselect.includes(row.id) && tableRef.value.toggleRowSelection(row, true))
  } finally {
    loading.value = false
  }
}

async function submit() {
  saving.value = true
  try {
    const s = await post('/admin/shipments', { order_ids: selected.value, ...form, freight: toCent(form.freight) })
    emit('update:modelValue', false)
    emit('created', s)
    ElMessage.success('发货单已生成')
    await ElMessageBox.confirm(`发货单 ${s.shipment_no} 已生成。现在打印送货单吗？司机扫单上的小程序码即可接单。`, '生成成功', {
      confirmButtonText: '打印送货单',
      cancelButtonText: '稍后',
      type: 'success',
    })
      .then(() => openWithToken(`/admin/shipments/${s.id}/print`))
      .catch(() => {})
  } finally {
    saving.value = false
  }
}
</script>

<style scoped lang="scss">
.first {
  margin-top: 0;
}

.small {
  font-size: 12px;
}

.form {
  margin-top: 20px;
}

.hint {
  display: flex;
  gap: 6px;
  align-items: flex-start;
  padding: 10px 12px;
  border-radius: 10px;
  background: #f2f7ff;
  color: #2c6bd6;
  font-size: 12px;
  line-height: 1.6;
}

.hint .el-icon {
  margin-top: 3px;
}
</style>
