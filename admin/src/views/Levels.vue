<template>
  <div class="fade-in">
    <div class="page-head">
      <div>
        <h1 class="page-title">会员等级</h1>
        <div class="page-sub">每个商品可按等级单独设价（在「商品管理」中设置），客户等级在「客户管理」中调整</div>
      </div>
      <el-button type="primary" icon="Plus" @click="edit()">新增等级</el-button>
    </div>

    <div class="levels">
      <div v-for="(lv, i) in levels" :key="lv.id" class="level" :style="{ animationDelay: i * 40 + 'ms' }">
        <div class="badge" :style="{ background: COLORS[i % COLORS.length] }">♛</div>
        <div class="flex1">
          <div class="lv-name">{{ lv.name }}</div>
          <div class="muted small">
            排序 {{ lv.sort }} · {{ lv.min_order_amount ? `起订金额 ¥${money(lv.min_order_amount)}` : '不限起订金额' }}
          </div>
        </div>
        <el-button text type="primary" @click="edit(lv)">编辑</el-button>
        <el-button text type="danger" @click="remove(lv)">删除</el-button>
      </div>
    </div>

    <el-dialog append-to-body v-model="dialog" :title="form.id ? '编辑等级' : '新增等级'" width="420px">
      <el-form label-width="90px">
        <el-form-item label="名称"><el-input v-model="form.name" placeholder="如 金牌" maxlength="10" /></el-form-item>
        <el-form-item label="排序"><el-input-number v-model="form.sort" :min="0" /><span class="muted small hint">数字越大等级越高</span></el-form-item>
        <el-form-item label="起订金额">
          <el-input-number v-model="form.minYuan" :min="0" :precision="2" :step="50" />
          <span class="muted small hint">元，0 表示不限</span>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { del, get, post, put } from '@/api'
import { money, toCent, toYuan } from '@/utils'

const COLORS = ['#8E8E93', '#A1A1AA', '#D4A017', '#5856D6', '#FF2D55', '#30B0C7']
const levels = ref([])
const dialog = ref(false)
const form = reactive({ id: 0, name: '', sort: 0, minYuan: 0 })

async function load() {
  levels.value = await get('/admin/levels')
}

function edit(lv) {
  Object.assign(form, lv ? { id: lv.id, name: lv.name, sort: lv.sort, minYuan: toYuan(lv.min_order_amount) } : { id: 0, name: '', sort: levels.value.length, minYuan: 0 })
  dialog.value = true
}

async function save() {
  if (!form.name.trim()) return ElMessage.warning('请输入名称')
  const body = { name: form.name.trim(), sort: form.sort, min_order_amount: toCent(form.minYuan) }
  if (form.id) await put(`/admin/levels/${form.id}`, body)
  else await post('/admin/levels', body)
  ElMessage.success('已保存')
  dialog.value = false
  load()
}

async function remove(lv) {
  await ElMessageBox.confirm(`删除等级「${lv.name}」？该等级的商品等级价也会一并删除。`, '删除等级', { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' })
  await del(`/admin/levels/${lv.id}`)
  ElMessage.success('已删除')
  load()
}

onMounted(load)
</script>

<style scoped lang="scss">
.small {
  font-size: 12px;
}

.hint {
  margin-left: 10px;
}

.levels {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
  gap: 14px;
}

.level {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 18px 16px 18px 20px;
  background: #fff;
  border-radius: 14px;
  animation: fade-in 0.35s var(--ease) both;
}

.badge {
  width: 46px;
  height: 46px;
  border-radius: 13px;
  color: #fff;
  font-size: 22px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.flex1 {
  flex: 1;
}

.lv-name {
  font-size: 17px;
  font-weight: 600;
}
</style>
