<template>
  <div class="fade-in">
    <div class="page-head">
      <div>
        <h1 class="page-title">仓储库存</h1>
        <div class="page-sub">原料和成品分开管理；打印二维码贴在货架上，仓管员用小程序扫码出入库；司机发车时自动扣减成品库存</div>
      </div>
      <div>
        <el-button icon="Printer" :disabled="!selection.length" @click="printLabels">打印标签（{{ selection.length }}）</el-button>
        <el-button v-if="tab === 'material'" type="primary" icon="Plus" @click="edit()">新增原料</el-button>
      </div>
    </div>

    <div class="stats">
      <div class="stat clickable" @click="switchTab('material', true)">
        <div class="stat-label">原料预警</div>
        <div class="stat-value" :class="{ warn: summary.warn_material }">{{ summary.warn_material || 0 }}</div>
      </div>
      <div class="stat clickable" @click="switchTab('product', true)">
        <div class="stat-label">成品预警</div>
        <div class="stat-value" :class="{ warn: summary.warn_product }">{{ summary.warn_product || 0 }}</div>
      </div>
      <div class="stat">
        <div class="stat-label">今日入库</div>
        <div class="stat-value">{{ summary.today?.in || 0 }}<span class="unit">笔</span></div>
      </div>
      <div class="stat">
        <div class="stat-label">今日出库</div>
        <div class="stat-value">{{ (summary.today?.out || 0) + (summary.today?.ship || 0) }}<span class="unit">笔</span></div>
      </div>
    </div>

    <div class="card">
      <div class="toolbar">
        <el-segmented v-model="tab" :options="tabs" @change="onTab" />
        <template v-if="tab !== 'logs'">
          <el-input v-model="keyword" placeholder="搜索名称 / 规格" prefix-icon="Search" clearable style="width: 220px" />
          <el-checkbox v-model="warnOnly">只看预警</el-checkbox>
          <el-checkbox v-model="showInactive">显示已停用</el-checkbox>
        </template>
        <template v-else>
          <el-select v-model="lq.type" placeholder="全部类型" clearable style="width: 130px" @change="loadLogs(1)">
            <el-option v-for="(t, k) in LOG_TYPE" :key="k" :label="t.label" :value="k" />
          </el-select>
          <el-select v-model="lq.kind" placeholder="原料和成品" clearable style="width: 130px" @change="loadLogs(1)">
            <el-option label="原料" value="material" />
            <el-option label="成品" value="product" />
          </el-select>
          <el-date-picker v-model="lq.range" type="daterange" value-format="YYYY-MM-DD" start-placeholder="开始日期"
                          end-placeholder="结束日期" style="width: 260px" @change="loadLogs(1)" />
          <el-input v-model="lq.keyword" placeholder="物品 / 备注" prefix-icon="Search" clearable style="width: 180px"
                    @change="loadLogs(1)" />
          <el-tag v-if="lq.item" closable @close="filterItem(null)">{{ lq.item.name }}</el-tag>
        </template>
      </div>

      <el-table v-if="tab !== 'logs'" v-loading="loading" :data="filtered" row-key="id"
                @selection-change="(v) => (selection = v)">
        <el-table-column type="selection" width="40" />
        <el-table-column label="名称" min-width="200">
          <template #default="{ row }">
            <div class="name">{{ row.name }} <el-tag v-if="!row.is_active" size="small" type="info">已停用</el-tag></div>
            <div class="muted small">{{ row.spec || '—' }}<span v-if="row.remark"> · {{ row.remark }}</span></div>
          </template>
        </el-table-column>
        <el-table-column label="当前库存" width="150" align="right">
          <template #default="{ row }">
            <span class="qty" :class="row.warn">{{ num(row.qty) }}</span> <span class="muted">{{ row.unit }}</span>
          </template>
        </el-table-column>
        <el-table-column label="预警下限" width="110" align="right">
          <template #default="{ row }">
            <span v-if="row.safety_qty">{{ num(row.safety_qty) }} {{ row.unit }}</span><span v-else class="muted">不预警</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100" align="center">
          <template #default="{ row }"><el-tag size="small" :type="WARN_TYPE[row.warn]">{{ row.warn_text }}</el-tag></template>
        </el-table-column>
        <el-table-column label="" width="320" align="right" fixed="right">
          <template #default="{ row }">
            <div class="ops">
              <el-button text type="success" :disabled="!row.is_active" @click="openMove(row, 'in')">入库</el-button>
              <el-button text type="warning" :disabled="!row.is_active" @click="openMove(row, 'out')">出库</el-button>
              <el-button text type="primary" :disabled="!row.is_active" @click="openMove(row, 'check')">盘点</el-button>
              <el-button text @click="filterItem(row)">流水</el-button>
              <el-button text @click="edit(row)">设置</el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>

      <template v-else>
        <el-table v-loading="loading" :data="logs">
          <el-table-column prop="created_at" label="时间" width="150" />
          <el-table-column label="物品" min-width="180">
            <template #default="{ row }">
              {{ row.name }} <span class="muted small">{{ row.spec }}</span>
              <el-tag size="small" type="info" class="kind">{{ row.kind === 'material' ? '原料' : '成品' }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="类型" width="100" align="center">
            <template #default="{ row }"><el-tag size="small" :type="LOG_TYPE[row.type]?.type">{{ row.type_text }}</el-tag></template>
          </el-table-column>
          <el-table-column label="变动" width="120" align="right">
            <template #default="{ row }">
              <span :class="row.qty >= 0 ? 'plus' : 'minus'">{{ row.qty >= 0 ? '+' : '' }}{{ num(row.qty) }}</span> {{ row.unit }}
            </template>
          </el-table-column>
          <el-table-column label="结存" width="110" align="right">
            <template #default="{ row }">{{ num(row.balance) }} {{ row.unit }}</template>
          </el-table-column>
          <el-table-column label="经手人" width="110">
            <template #default="{ row }">{{ row.operator || (row.type === 'ship' ? '系统' : '—') }}</template>
          </el-table-column>
          <el-table-column prop="remark" label="备注" min-width="160" show-overflow-tooltip />
        </el-table>
        <el-pagination
          v-model:current-page="lq.page"
          v-model:page-size="lq.size"
          :total="logTotal"
          :page-sizes="[20, 50, 100]"
          layout="total, sizes, prev, pager, next"
          background
          @current-change="loadLogs()"
          @size-change="loadLogs(1)"
        />
      </template>
    </div>

    <!-- 出入库 / 盘点 -->
    <el-dialog append-to-body v-model="moveDialog" :title="`${MOVE_TEXT[mv.type]} · ${mv.item?.name}`" width="420px">
      <el-form label-width="90px" @submit.prevent>
        <el-form-item label="当前结存">{{ num(mv.item?.qty) }} {{ mv.item?.unit }}</el-form-item>
        <el-form-item :label="mv.type === 'check' ? '实际数量' : '数量'">
          <el-input-number v-model="mv.qty" :min="0" :precision="3" :step="1" controls-position="right" style="width: 180px" />
          <span class="muted unit-after">{{ mv.item?.unit }}</span>
        </el-form-item>
        <el-form-item v-if="mv.type === 'check'" label="盘盈 / 盘亏">
          <span :class="checkDiff >= 0 ? 'plus' : 'minus'">{{ checkDiff >= 0 ? '+' : '' }}{{ num(checkDiff) }} {{ mv.item?.unit }}</span>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="mv.remark" maxlength="200" :placeholder="MOVE_TIP[mv.type]" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="moveDialog = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitMove">确认{{ MOVE_TEXT[mv.type] }}</el-button>
      </template>
    </el-dialog>

    <!-- 原料新增 / 设置 -->
    <el-dialog append-to-body v-model="editDialog" :title="form.id ? '库存设置' : '新增原料'" width="460px">
      <el-form label-width="90px" @submit.prevent>
        <template v-if="form.kind !== 'product'">
          <el-form-item label="名称"><el-input v-model="form.name" maxlength="64" placeholder="如 高筋面粉" /></el-form-item>
          <el-form-item label="规格"><el-input v-model="form.spec" maxlength="64" placeholder="如 25kg/袋" /></el-form-item>
          <el-form-item label="单位"><el-input v-model="form.unit" maxlength="16" placeholder="如 公斤 / 袋 / 桶" /></el-form-item>
          <el-form-item label="排序"><el-input-number v-model="form.sort" :min="0" controls-position="right" /></el-form-item>
        </template>
        <el-form-item v-else label="成品">
          {{ form.name }} <span class="muted">{{ form.spec }}</span>
          <div class="muted small tip">名称、规格、单位跟随商品，请在商品管理中修改</div>
        </el-form-item>
        <el-form-item label="预警下限">
          <el-input-number v-model="form.safety_qty" :min="0" :precision="3" controls-position="right" style="width: 180px" />
          <span class="muted unit-after">{{ form.unit }}</span>
          <div class="muted small tip">库存不高于该数量时提醒补货，填 0 不预警</div>
        </el-form-item>
        <el-form-item label="备注"><el-input v-model="form.remark" maxlength="255" placeholder="如 供应商、存放位置" /></el-form-item>
        <el-form-item label="状态"><el-switch v-model="form.is_active" active-text="启用" inactive-text="停用" inline-prompt /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editDialog = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, inject, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { get, openWithToken, post, put } from '@/api'

const refreshBadges = inject('refreshBadges', () => {})
const tabs = [
  { label: '原料', value: 'material' },
  { label: '成品', value: 'product' },
  { label: '出入库流水', value: 'logs' },
]
const WARN_TYPE = { negative: 'danger', empty: 'danger', low: 'warning', normal: 'success' }
const LOG_TYPE = {
  in: { label: '入库', type: 'success' },
  out: { label: '出库', type: 'warning' },
  check: { label: '盘点', type: 'primary' },
  ship: { label: '发货出库', type: 'info' },
}
const MOVE_TEXT = { in: '入库', out: '出库', check: '盘点' }
const MOVE_TIP = { in: '如 供应商、批次', out: '如 早班领料', check: '如 月底盘点' }

const tab = ref('material')
const items = ref([])
const summary = ref({})
const loading = ref(false)
const keyword = ref('')
const warnOnly = ref(false)
const showInactive = ref(false)
const selection = ref([])

// 数量最多 3 位小数，去掉多余的 0
const num = (v) => (v == null ? '' : String(Number(Number(v).toFixed(3))))

const filtered = computed(() =>
  items.value.filter(
    (i) =>
      i.kind === tab.value &&
      (showInactive.value || i.is_active) &&
      (!warnOnly.value || (i.warn !== 'normal' && i.is_active)) &&
      (!keyword.value || `${i.name}${i.spec}`.includes(keyword.value)),
  ),
)

async function load() {
  loading.value = true
  try {
    const [rows, s] = await Promise.all([get('/stock/items'), get('/stock/summary')])
    items.value = rows
    summary.value = s
  } finally {
    loading.value = false
  }
}

function switchTab(kind, warn) {
  tab.value = kind
  warnOnly.value = warn
}

function onTab(v) {
  selection.value = []
  if (v === 'logs') loadLogs(1)
}

// ---------- 流水 ----------

const logs = ref([])
const logTotal = ref(0)
const lq = reactive({ type: '', kind: '', keyword: '', range: null, item: null, page: 1, size: 20 })

async function loadLogs(page) {
  if (page) lq.page = page
  loading.value = true
  try {
    const res = await get('/stock/logs', {
      type: lq.type || '', kind: lq.kind || '', keyword: lq.keyword || '', item_id: lq.item?.id || '',
      date_from: lq.range?.[0] || '', date_to: lq.range?.[1] || '', page: lq.page, size: lq.size,
    })
    logs.value = res.items
    logTotal.value = res.total
  } finally {
    loading.value = false
  }
}

function filterItem(row) {
  lq.item = row
  tab.value = 'logs'
  loadLogs(1)
}

// ---------- 出入库 ----------

const moveDialog = ref(false)
const saving = ref(false)
const mv = reactive({ item: null, type: 'in', qty: 0, remark: '' })
const checkDiff = computed(() => Number(((mv.qty || 0) - (mv.item?.qty || 0)).toFixed(3)))

function openMove(row, type) {
  Object.assign(mv, { item: row, type, qty: type === 'check' ? Math.max(row.qty, 0) : 0, remark: '' })
  moveDialog.value = true
}

async function submitMove() {
  if (mv.type !== 'check' && !(mv.qty > 0)) return ElMessage.warning('请输入数量')
  saving.value = true
  try {
    await post(`/stock/items/${mv.item.id}/move`, { type: mv.type, qty: mv.qty, remark: mv.remark })
    ElMessage.success(`${MOVE_TEXT[mv.type]}成功`)
    moveDialog.value = false
    load()
    refreshBadges()
  } finally {
    saving.value = false
  }
}

// ---------- 新增 / 设置 ----------

const editDialog = ref(false)
const blank = { id: 0, kind: 'material', name: '', spec: '', unit: '公斤', safety_qty: 0, remark: '', is_active: true, sort: 0 }
const form = reactive({ ...blank })

function edit(row) {
  Object.assign(form, row ? { ...row } : { ...blank })
  editDialog.value = true
}

async function save() {
  if (!form.name.trim() || !form.unit.trim()) return ElMessage.warning('请填写名称和单位')
  const body = { name: form.name, spec: form.spec, unit: form.unit, safety_qty: form.safety_qty || 0,
                 remark: form.remark, is_active: form.is_active, sort: form.sort }
  saving.value = true
  try {
    if (form.id) await put(`/stock/items/${form.id}`, body)
    else await post('/stock/items', body)
    ElMessage.success('已保存')
    editDialog.value = false
    load()
    refreshBadges()
  } finally {
    saving.value = false
  }
}

function printLabels() {
  openWithToken('/stock/labels', { ids: selection.value.map((i) => i.id).join(',') })
}

onMounted(load)
</script>

<style scoped lang="scss">
.small {
  font-size: 12px;
}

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
  font-size: 28px;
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

.name {
  font-weight: 600;
}

.qty {
  font-size: 15px;
  font-weight: 600;
}

.qty.negative,
.qty.empty,
.minus {
  color: #ff3b30;
}

.qty.low {
  color: #e07f00;
}

.plus {
  color: #248a3d;
}

.kind {
  margin-left: 6px;
}

/* 5 个操作按钮保持一行：去掉按钮之间的默认间距 */
.ops {
  display: flex;
  justify-content: flex-end;
  flex-wrap: nowrap;
}

.ops .el-button + .el-button {
  margin-left: 0;
}

.unit-after {
  margin-left: 8px;
}

.tip {
  width: 100%;
  line-height: 1.5;
}
</style>
