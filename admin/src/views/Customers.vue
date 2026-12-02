<template>
  <div class="fade-in">
    <div class="page-head">
      <div>
        <h1 class="page-title">客户管理</h1>
        <div class="page-sub">客户在小程序登录后自动出现在这里，可设置会员等级、月结和专属价</div>
      </div>
    </div>

    <div class="card">
      <div class="toolbar">
        <el-input v-model="q.keyword" placeholder="单位 / 联系人 / 手机号 / 昵称" prefix-icon="Search" clearable style="width: 260px" @change="search" />
        <el-select v-model="q.level_id" placeholder="会员等级" clearable style="width: 140px" @change="search">
          <el-option label="未设置" :value="0" />
          <el-option v-for="lv in levels" :key="lv.id" :label="lv.name" :value="lv.id" />
        </el-select>
      </div>

      <el-table v-loading="loading" :data="rows" @row-click="openEdit">
        <el-table-column label="客户" min-width="200">
          <template #default="{ row }">
            <div class="cust">
              <el-avatar :size="36" :src="row.avatar || undefined" class="avatar">{{ (row.company || row.nickname || '客').slice(0, 1) }}</el-avatar>
              <div>
                <div class="name">{{ row.company || row.nickname }} <el-tag v-if="row.is_driver" size="small" type="info" round>司机</el-tag></div>
                <div class="muted small">{{ row.contact_name }} {{ row.phone || '未绑定手机' }}</div>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="等级" width="100">
          <template #default="{ row }"><el-tag effect="dark" :color="levelColor(row.level_id)" class="level-tag" round>{{ row.level_name }}</el-tag></template>
        </el-table-column>
        <el-table-column label="结算" width="80">
          <template #default="{ row }"><el-tag v-if="row.monthly_credit" type="primary" size="small">月结</el-tag><span v-else class="muted">现结</span></template>
        </el-table-column>
        <el-table-column label="订单数" width="90" align="right"><template #default="{ row }">{{ row.order_count }}</template></el-table-column>
        <el-table-column label="累计金额" width="120" align="right">
          <template #default="{ row }"><span class="money">¥{{ money(row.order_amount) }}</span></template>
        </el-table-column>
        <el-table-column label="最近下单" width="150"><template #default="{ row }">{{ row.last_order_at || '—' }}</template></el-table-column>
        <el-table-column label="状态" width="80" align="center">
          <template #default="{ row }"><el-tag :type="row.is_active ? 'success' : 'info'" size="small">{{ row.is_active ? '正常' : '停用' }}</el-tag></template>
        </el-table-column>
        <el-table-column label="" width="90" align="center">
          <template #default="{ row }"><el-button text type="primary" @click.stop="openEdit(row)">设置</el-button></template>
        </el-table-column>
        <template #empty><el-empty description="暂无客户" /></template>
      </el-table>

      <el-pagination v-model:current-page="q.page" :page-size="q.size" :total="total" layout="total, prev, pager, next" background @current-change="load" />
    </div>

    <el-drawer append-to-body v-model="drawer" size="560px" :title="cur ? cur.company || cur.nickname : ''">
      <div v-if="cur" v-loading="saving">
        <div class="kv">
          <div class="kv-row"><span class="k">联系人</span><span class="v">{{ cur.contact_name || '—' }}</span></div>
          <div class="kv-row"><span class="k">手机号</span><span class="v">{{ cur.phone || '未绑定' }}</span></div>
          <div class="kv-row"><span class="k">注册时间</span><span class="v">{{ cur.created_at }}</span></div>
          <div class="kv-row"><span class="k">订单</span><span class="v">{{ cur.order_count }} 单 · ¥{{ money(cur.order_amount) }}</span></div>
        </div>

        <div class="section-label">基础设置</div>
        <el-form label-width="84px">
          <el-form-item label="单位名称"><el-input v-model="form.company" /></el-form-item>
          <el-form-item label="会员等级">
            <el-radio-group v-model="form.level_id">
              <el-radio-button v-for="lv in levels" :key="lv.id" :value="lv.id">{{ lv.name }}</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="月结客户">
            <el-switch v-model="form.monthly_credit" />
            <span class="muted small hint">开启后下单无需付款，按月统一结算</span>
          </el-form-item>
          <el-form-item label="账号状态">
            <el-switch v-model="form.is_active" active-text="正常" inactive-text="停用" inline-prompt />
          </el-form-item>
        </el-form>

        <div class="section-label special-head">
          <span>专属价（优先于等级价）</span>
          <el-select v-model="addPid" placeholder="添加商品" size="small" filterable style="width: 180px" @change="addSpecial">
            <el-option v-for="p in products.filter((x) => !(x.id in form.special))" :key="p.id" :label="`${p.name} ${p.spec}`" :value="p.id" />
          </el-select>
        </div>
        <div v-if="!Object.keys(form.special).length" class="empty-special muted">暂未设置专属价</div>
        <div v-for="(price, pid) in form.special" :key="pid" class="special">
          <div class="flex1">
            <div>{{ product(pid)?.name }} <span class="muted small">{{ product(pid)?.spec }}</span></div>
            <div class="muted small">标准价 ¥{{ money(product(pid)?.price) }}</div>
          </div>
          <el-input-number v-model="form.special[pid]" :min="0" :precision="2" :step="0.5" size="small" controls-position="right" />
          <el-icon class="remove" @click="delete form.special[pid]"><CircleClose /></el-icon>
        </div>

        <div class="footer">
          <el-button @click="drawer = false">取消</el-button>
          <el-button type="primary" :loading="saving" @click="save">保存</el-button>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { get, put } from '@/api'
import { money, toCent, toYuan } from '@/utils'

const q = reactive({ keyword: '', level_id: null, page: 1, size: 20 })
const rows = ref([])
const total = ref(0)
const loading = ref(false)
const levels = ref([])
const products = ref([])
const drawer = ref(false)
const cur = ref(null)
const saving = ref(false)
const addPid = ref(null)
const form = reactive({ company: '', level_id: null, monthly_credit: false, is_active: true, special: {} })

const LEVEL_COLORS = ['#8E8E93', '#A1A1AA', '#D4A017', '#5856D6', '#FF2D55', '#30B0C7']
const levelColor = (id) => {
  const i = levels.value.findIndex((l) => l.id === id)
  return LEVEL_COLORS[Math.max(i, 0) % LEVEL_COLORS.length]
}
const product = (pid) => products.value.find((p) => p.id === Number(pid))

async function load() {
  loading.value = true
  try {
    const res = await get('/admin/customers', { ...q, level_id: q.level_id ?? undefined })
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

async function openEdit(row) {
  drawer.value = true
  cur.value = row
  saving.value = true
  try {
    const d = await get(`/admin/customers/${row.id}`)
    cur.value = d
    const special = {}
    for (const [k, v] of Object.entries(d.special_prices)) special[k] = toYuan(v)
    Object.assign(form, {
      company: d.company,
      level_id: d.level_id || levels.value[0]?.id,
      monthly_credit: d.monthly_credit,
      is_active: d.is_active,
      special,
    })
  } finally {
    saving.value = false
  }
}

function addSpecial(pid) {
  const p = product(pid)
  form.special[pid] = toYuan(p.price)
  addPid.value = null
}

async function save() {
  const special_prices = {}
  for (const [k, v] of Object.entries(form.special)) special_prices[k] = toCent(v)
  saving.value = true
  try {
    await put(`/admin/customers/${cur.value.id}`, {
      company: form.company,
      level_id: form.level_id,
      monthly_credit: form.monthly_credit,
      is_active: form.is_active,
      special_prices,
    })
    ElMessage.success('已保存')
    drawer.value = false
    load()
  } finally {
    saving.value = false
  }
}

onMounted(async () => {
  ;[levels.value, products.value] = await Promise.all([get('/admin/levels'), get('/admin/products')])
  load()
})
</script>

<style scoped lang="scss">
.small {
  font-size: 12px;
}

.cust {
  display: flex;
  align-items: center;
  gap: 12px;
}

.avatar {
  background: linear-gradient(135deg, #ffcc80, #ff9500);
  color: #fff;
  font-weight: 600;
  flex-shrink: 0;
}

.name {
  font-weight: 600;
}

.level-tag {
  border: none;
}

.hint {
  margin-left: 10px;
}

.special-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.empty-special {
  padding: 18px;
  text-align: center;
  background: #f7f7f9;
  border-radius: 12px;
}

.special {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 12px;
  background: #f7f7f9;
  margin-bottom: 8px;
}

.flex1 {
  flex: 1;
}

.remove {
  color: var(--label-2);
  cursor: pointer;
}

.remove:hover {
  color: #ff3b30;
}

.footer {
  display: flex;
  justify-content: flex-end;
  margin-top: 24px;
}

:deep(.el-table__row) {
  cursor: pointer;
}
</style>
