<template>
  <div class="fade-in">
    <div class="page-head">
      <div>
        <h1 class="page-title">员工账号</h1>
        <div class="page-sub">员工用手机号 + 密码登录后台；只有管理员可以管理员工账号</div>
      </div>
      <el-button type="primary" icon="Plus" @click="edit()">新增员工</el-button>
    </div>

    <div class="card">
      <el-table v-loading="loading" :data="rows">
        <el-table-column label="员工" min-width="180">
          <template #default="{ row }">
            <div class="who">
              <el-avatar :size="34" class="avatar">{{ row.nickname.slice(0, 1) }}</el-avatar>
              <div>
                <div class="name">{{ row.nickname }} <el-tag v-if="row.id === me?.id" size="small" round>我</el-tag></div>
                <div class="muted small">{{ row.phone }}</div>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="角色" width="110">
          <template #default="{ row }"><el-tag :type="row.role === 'admin' ? 'warning' : 'info'">{{ row.role === 'admin' ? '管理员' : '员工' }}</el-tag></template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }"><el-tag :type="row.is_active ? 'success' : 'info'" size="small">{{ row.is_active ? '正常' : '已停用' }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="170" />
        <el-table-column label="" width="80" align="center">
          <template #default="{ row }"><el-button text type="primary" @click="edit(row)">编辑</el-button></template>
        </el-table-column>
      </el-table>
    </div>

    <el-dialog append-to-body v-model="dialog" :title="form.id ? '编辑员工' : '新增员工'" width="440px">
      <el-form label-width="80px">
        <el-form-item label="姓名"><el-input v-model="form.nickname" maxlength="16" /></el-form-item>
        <el-form-item label="手机号"><el-input v-model="form.phone" maxlength="11" /></el-form-item>
        <el-form-item :label="form.id ? '重置密码' : '密码'">
          <el-input v-model="form.password" type="password" show-password :placeholder="form.id ? '不修改请留空' : '至少 6 位'" />
        </el-form-item>
        <el-form-item label="角色">
          <el-radio-group v-model="form.role">
            <el-radio-button value="staff">员工</el-radio-button>
            <el-radio-button value="admin">管理员</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="状态"><el-switch v-model="form.is_active" active-text="正常" inactive-text="停用" inline-prompt /></el-form-item>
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
import { ElMessage } from 'element-plus'
import { auth, get, post, put } from '@/api'

const me = auth.user
const rows = ref([])
const loading = ref(false)
const dialog = ref(false)
const form = reactive({ id: 0, nickname: '', phone: '', password: '', role: 'staff', is_active: true })

async function load() {
  loading.value = true
  try {
    rows.value = await get('/admin/staff')
  } finally {
    loading.value = false
  }
}

function edit(row) {
  Object.assign(form, row ? { ...row, password: '' } : { id: 0, nickname: '', phone: '', password: '', role: 'staff', is_active: true })
  dialog.value = true
}

async function save() {
  if (!form.nickname.trim()) return ElMessage.warning('请输入姓名')
  const { id, created_at, ...body } = form
  if (id) await put(`/admin/staff/${id}`, body)
  else await post('/admin/staff', body)
  ElMessage.success('已保存')
  dialog.value = false
  load()
}

onMounted(load)
</script>

<style scoped lang="scss">
.small {
  font-size: 12px;
}

.who {
  display: flex;
  align-items: center;
  gap: 12px;
}

.avatar {
  background: linear-gradient(135deg, #5ac8fa, #007aff);
  color: #fff;
  font-weight: 600;
}

.name {
  font-weight: 600;
}
</style>
