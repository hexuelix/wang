<template>
  <div class="fade-in">
    <div class="page-head">
      <div>
        <h1 class="page-title">商品管理</h1>
        <div class="page-sub">价格优先级：客户专属价 › 会员等级价 › 标准价。调价不影响已下订单</div>
      </div>
      <el-button type="primary" icon="Plus" @click="edit()">新增商品</el-button>
    </div>

    <div class="layout">
      <!-- 分类 -->
      <div class="card cats">
        <div class="cats-head">
          <span class="card-title">分类</span>
          <el-button text type="primary" icon="Plus" @click="editCategory()">新增</el-button>
        </div>
        <div class="cat" :class="{ active: catId === 0 }" @click="catId = 0">
          <span>全部商品</span><span class="muted">{{ products.length }}</span>
        </div>
        <div v-for="c in categories" :key="c.id" class="cat" :class="{ active: catId === c.id }" @click="catId = c.id">
          <span class="cat-name">{{ c.name }}</span>
          <span class="cat-ops" @click.stop>
            <el-icon @click="editCategory(c)"><EditPen /></el-icon>
            <el-icon @click="removeCategory(c)"><Delete /></el-icon>
          </span>
          <span class="muted count">{{ c.product_count }}</span>
        </div>
      </div>

      <!-- 商品 -->
      <div class="card list">
        <div class="toolbar">
          <el-input v-model="keyword" placeholder="搜索商品" prefix-icon="Search" clearable style="width: 220px" />
          <el-segmented v-model="saleFilter" :options="saleOptions" />
        </div>
        <el-table v-loading="loading" :data="filtered" row-key="id">
          <el-table-column label="商品" min-width="220">
            <template #default="{ row }">
              <div class="prod">
                <el-image v-if="row.image" :src="row.image" fit="cover" class="thumb" />
                <div v-else class="thumb placeholder">{{ row.name.slice(0, 1) }}</div>
                <div>
                  <div class="prod-name">{{ row.name }}</div>
                  <div class="muted small">{{ row.spec }} · {{ catName(row.category_id) }}<span v-if="row.min_qty > 1"> · {{ row.min_qty }}{{ row.unit }}起订</span></div>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="标准价" width="96" align="right">
            <template #default="{ row }"><span class="money">¥{{ money(row.price) }}</span></template>
          </el-table-column>
          <el-table-column v-for="lv in paidLevels" :key="lv.id" :label="lv.name" width="86" align="right">
            <template #default="{ row }">
              <span v-if="row.level_prices[lv.id] != null">¥{{ money(row.level_prices[lv.id]) }}</span>
              <span v-else class="muted">—</span>
            </template>
          </el-table-column>
          <el-table-column label="库存" width="120">
            <template #default="{ row }">
              <el-select :model-value="row.stock_status" size="small" @change="(v) => quickSave(row, { stock_status: v })">
                <el-option v-for="s in STOCK_STATUS" :key="s.value" :label="s.label" :value="s.value" />
              </el-select>
            </template>
          </el-table-column>
          <el-table-column label="上架" width="72" align="center">
            <template #default="{ row }">
              <el-switch :model-value="row.on_sale" @change="(v) => quickSave(row, { on_sale: v })" />
            </template>
          </el-table-column>
          <el-table-column label="" width="70" align="center">
            <template #default="{ row }"><el-button text type="primary" @click="edit(row)">编辑</el-button></template>
          </el-table-column>
          <template #empty><el-empty description="暂无商品" /></template>
        </el-table>
      </div>
    </div>

    <!-- 商品编辑 -->
    <el-dialog append-to-body v-model="dialog" :title="form.id ? '编辑商品' : '新增商品'" width="640px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="86px">
        <el-form-item label="商品图片">
          <el-upload :show-file-list="false" :http-request="onUpload" accept="image/*" class="uploader">
            <el-image v-if="form.image" :src="form.image" fit="cover" class="upload-img" />
            <div v-else class="upload-empty"><el-icon :size="22"><Plus /></el-icon><span>上传图片</span></div>
          </el-upload>
          <el-button v-if="form.image" text type="danger" @click="form.image = ''">移除</el-button>
        </el-form-item>
        <el-row :gutter="12">
          <el-col :span="14"><el-form-item label="名称" prop="name"><el-input v-model="form.name" maxlength="30" /></el-form-item></el-col>
          <el-col :span="10">
            <el-form-item label="分类" prop="category_id">
              <el-select v-model="form.category_id" placeholder="选择分类">
                <el-option v-for="c in categories" :key="c.id" :label="c.name" :value="c.id" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="12">
          <el-col :span="10"><el-form-item label="规格"><el-input v-model="form.spec" placeholder="如 10个/袋" /></el-form-item></el-col>
          <el-col :span="7"><el-form-item label="单位" label-width="50px"><el-input v-model="form.unit" placeholder="袋" /></el-form-item></el-col>
          <el-col :span="7"><el-form-item label="起订" label-width="50px"><el-input-number v-model="form.min_qty" :min="1" controls-position="right" style="width: 100%" /></el-form-item></el-col>
        </el-row>
        <el-form-item label="介绍"><el-input v-model="form.description" type="textarea" :rows="2" /></el-form-item>

        <div class="section-label">价格（元）</div>
        <div class="price-grid">
          <div class="price-item main">
            <span>标准价</span>
            <el-input-number v-model="form.priceYuan" :min="0" :precision="2" :step="0.5" controls-position="right" />
          </div>
          <div v-for="lv in paidLevels" :key="lv.id" class="price-item">
            <span>{{ lv.name }}</span>
            <el-input-number v-model="form.levelYuan[lv.id]" :min="0" :precision="2" :step="0.5" controls-position="right" placeholder="同标准价" />
          </div>
        </div>
        <div class="muted small tip">等级价留空则按标准价销售；「{{ levels[0]?.name || '普通' }}」等级一般不单独设价</div>

        <el-row :gutter="12" class="row-gap">
          <el-col :span="8">
            <el-form-item label="库存状态">
              <el-select v-model="form.stock_status">
                <el-option v-for="s in STOCK_STATUS" :key="s.value" :label="s.label" :value="s.value" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8"><el-form-item label="排序"><el-input-number v-model="form.sort" controls-position="right" style="width: 100%" /></el-form-item></el-col>
          <el-col :span="8"><el-form-item label="上架"><el-switch v-model="form.on_sale" /></el-form-item></el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { del, get, post, put, uploadImage } from '@/api'
import { STOCK_STATUS, money, toCent, toYuan } from '@/utils'

const products = ref([])
const categories = ref([])
const levels = ref([])
const loading = ref(false)
const catId = ref(0)
const keyword = ref('')
const saleFilter = ref('all')
const saleOptions = [
  { label: '全部', value: 'all' },
  { label: '在售', value: 'on' },
  { label: '已下架', value: 'off' },
]

// 第一个（最低）等级通常按标准价，表格和表单里只展示其余等级
const paidLevels = computed(() => levels.value.slice(1))

const filtered = computed(() =>
  products.value.filter(
    (p) =>
      (!catId.value || p.category_id === catId.value) &&
      (!keyword.value || p.name.includes(keyword.value)) &&
      (saleFilter.value === 'all' || (saleFilter.value === 'on' ? p.on_sale : !p.on_sale)),
  ),
)

const catName = (id) => categories.value.find((c) => c.id === id)?.name || ''

async function load() {
  loading.value = true
  try {
    ;[products.value, categories.value, levels.value] = await Promise.all([
      get('/admin/products'),
      get('/admin/categories'),
      get('/admin/levels'),
    ])
  } finally {
    loading.value = false
  }
}

function payload(p, patch = {}) {
  const { id, ...rest } = { ...p, ...patch }
  return rest
}

async function quickSave(row, patch) {
  const saved = await put(`/admin/products/${row.id}`, payload(row, patch))
  Object.assign(row, saved)
  ElMessage.success('已更新')
}

// ---------- 编辑商品 ----------
const dialog = ref(false)
const saving = ref(false)
const formRef = ref()
const empty = () => ({
  id: 0, category_id: null, name: '', spec: '', unit: '袋', image: '', description: '',
  priceYuan: 0, levelYuan: {}, stock_status: 'normal', on_sale: true, min_qty: 1, sort: 0,
})
const form = reactive(empty())
const rules = {
  name: [{ required: true, message: '请输入名称', trigger: 'blur' }],
  category_id: [{ required: true, message: '请选择分类', trigger: 'change' }],
}

function edit(p) {
  Object.assign(form, empty())
  if (p) {
    const levelYuan = {}
    for (const [k, v] of Object.entries(p.level_prices)) levelYuan[k] = toYuan(v)
    Object.assign(form, { ...p, priceYuan: toYuan(p.price), levelYuan })
  } else if (catId.value) {
    form.category_id = catId.value
  }
  dialog.value = true
  setTimeout(() => formRef.value?.clearValidate())
}

async function onUpload({ file }) {
  form.image = await uploadImage(file, 'product')
}

async function save() {
  await formRef.value.validate()
  const level_prices = {}
  for (const [k, v] of Object.entries(form.levelYuan)) if (v != null && v !== '') level_prices[k] = toCent(v)
  const { id, priceYuan, levelYuan, ...rest } = form
  const body = { ...rest, price: toCent(priceYuan), level_prices }
  saving.value = true
  try {
    if (id) await put(`/admin/products/${id}`, body)
    else await post('/admin/products', body)
    ElMessage.success('已保存')
    dialog.value = false
    load()
  } finally {
    saving.value = false
  }
}

// ---------- 分类 ----------
async function editCategory(c) {
  const { value } = await ElMessageBox.prompt('分类名称', c ? '编辑分类' : '新增分类', {
    inputValue: c?.name || '',
    inputValidator: (v) => !!v?.trim() || '请输入名称',
    confirmButtonText: '保存',
    cancelButtonText: '取消',
  })
  if (c) await put(`/admin/categories/${c.id}`, { name: value.trim(), sort: c.sort })
  else await post('/admin/categories', { name: value.trim(), sort: categories.value.length })
  categories.value = await get('/admin/categories')
}

async function removeCategory(c) {
  await ElMessageBox.confirm(`删除分类「${c.name}」？`, '删除分类', { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' })
  await del(`/admin/categories/${c.id}`)
  if (catId.value === c.id) catId.value = 0
  categories.value = await get('/admin/categories')
}

onMounted(load)
</script>

<style scoped lang="scss">
.small {
  font-size: 12px;
}

.layout {
  display: grid;
  grid-template-columns: 220px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.layout .card + .card {
  margin-top: 0;
}

.cats {
  padding: 14px 10px;
  position: sticky;
  top: 80px;
}

.cats-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 8px 8px;
}

.card-title {
  font-weight: 600;
}

.cat {
  display: flex;
  align-items: center;
  gap: 6px;
  height: 40px;
  padding: 0 10px;
  border-radius: 10px;
  cursor: pointer;
  transition: background 0.2s;
}

.cat:hover {
  background: #f7f7f9;
}

.cat.active {
  background: #fff4e6;
  color: #e07f00;
  font-weight: 600;
}

.cat > span:first-child {
  flex: 1;
}

.cat-ops {
  display: none;
  gap: 6px;
  color: var(--label-2);
}

.cat-ops .el-icon:hover {
  color: var(--tint);
}

.cat:hover .cat-ops {
  display: flex;
}

.cat:hover .count {
  display: none;
}

.prod {
  display: flex;
  align-items: center;
  gap: 12px;
}

.thumb {
  width: 48px;
  height: 48px;
  border-radius: 10px;
  flex-shrink: 0;
}

.thumb.placeholder {
  background: linear-gradient(135deg, #ffe8c7, #ffc98a);
  color: rgba(120, 72, 20, 0.6);
  font-weight: 700;
  font-size: 20px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.prod-name {
  font-weight: 600;
}

.uploader :deep(.el-upload) {
  border-radius: 12px;
  overflow: hidden;
}

.upload-img,
.upload-empty {
  width: 96px;
  height: 96px;
}

.upload-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  background: #f2f2f7;
  color: var(--label-2);
  font-size: 12px;
  border: 1px dashed #d1d1d6;
  border-radius: 12px;
}

.price-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 10px;
}

.price-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 12px;
  border-radius: 10px;
  background: #f7f7f9;
}

.price-item.main {
  background: #fff4e6;
  font-weight: 600;
}

.price-item .el-input-number {
  width: 150px;
}

.tip {
  margin-top: 8px;
}

.row-gap {
  margin-top: 16px;
}
</style>
