<template>
  <div class="shell">
    <aside class="side" :class="{ collapsed }">
      <div class="brand">
        <img class="logo" src="/logo.png" alt="馒小皖" />
        <div v-show="!collapsed" class="brand-text">
          <div class="brand-name">馒小皖</div>
          <div class="brand-sub">集团管理后台</div>
        </div>
      </div>
      <nav class="nav">
        <router-link
          v-for="m in visibleMenus"
          :key="m.name"
          :to="m.path"
          class="nav-item"
          :class="{ active: route.name === m.name }"
          :title="collapsed ? m.title : ''"
        >
          <el-icon :size="18"><component :is="m.icon" /></el-icon>
          <span v-show="!collapsed">{{ m.title }}</span>
          <span v-if="badge(m.name) && !collapsed" class="nav-badge">{{ badge(m.name) }}</span>
        </router-link>
      </nav>
      <div class="collapse-btn" @click="collapsed = !collapsed">
        <el-icon><component :is="collapsed ? 'Expand' : 'Fold'" /></el-icon>
      </div>
    </aside>

    <section class="main">
      <header class="topbar">
        <div class="crumb">{{ route.meta.title }}</div>
        <div class="top-right">
          <el-tooltip content="刷新" placement="bottom">
            <el-button circle text @click="refreshView"><el-icon><Refresh /></el-icon></el-button>
          </el-tooltip>
          <el-dropdown trigger="click" @command="onCommand">
            <div class="me">
              <div class="me-avatar">{{ (user?.nickname || '管').slice(0, 1) }}</div>
              <div class="me-text">
                <div class="me-name">{{ user?.nickname || '管理员' }}</div>
                <div class="me-role">{{ ROLE_TEXT[user?.role] || '员工' }}</div>
              </div>
              <el-icon class="muted"><ArrowDown /></el-icon>
            </div>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="password" icon="Lock">修改密码</el-dropdown-item>
                <el-dropdown-item command="logout" icon="SwitchButton" divided>退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </header>

      <main class="content">
        <router-view v-slot="{ Component }">
          <transition name="page" mode="out-in">
            <component :is="Component" :key="viewKey" />
          </transition>
        </router-view>
      </main>
    </section>

    <el-dialog append-to-body v-model="pwdVisible" title="修改密码" width="400px">
      <el-form label-position="top" @submit.prevent>
        <el-form-item label="新密码">
          <el-input v-model="pwd1" type="password" show-password placeholder="至少 6 位" />
        </el-form-item>
        <el-form-item label="确认新密码">
          <el-input v-model="pwd2" type="password" show-password @keyup.enter="savePassword" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="pwdVisible = false">取消</el-button>
        <el-button type="primary" @click="savePassword">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, provide, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { auth, get, put } from '@/api'
import { menus } from '@/router'

const route = useRoute()
const router = useRouter()
const user = ref(auth.user)
const collapsed = ref(localStorage.getItem('mxw_side_collapsed') === '1')
const viewKey = ref(0)
const counts = ref({})

const visibleMenus = computed(() => menus.filter((m) => m.roles.includes(user.value?.role)))
const ROLE_TEXT = { admin: '管理员', staff: '员工', warehouse: '仓管员' }

// 侧栏角标：待处理数量
async function loadCounts() {
  const isWarehouse = user.value?.role === 'warehouse'
  const [d, stock] = await Promise.all([
    isWarehouse ? null : get('/admin/dashboard', null, { silent: true }).catch(() => null),
    get('/stock/summary', null, { silent: true }).catch(() => null),
  ])
  const s = d?.by_status || {}
  counts.value = {
    orders: (d?.reviewing_payments || 0) + (d?.refunding || 0),
    production: (s.pending_produce || 0) + (s.producing || 0),
    shipments: s.pending_ship || 0,
    inventory: stock?.warn_total || 0,
  }
}
const badge = (name) => counts.value[name] || 0
provide('refreshBadges', loadCounts)

let timer
onMounted(() => {
  loadCounts()
  timer = setInterval(loadCounts, 60000)
})
onUnmounted(() => clearInterval(timer))

function refreshView() {
  viewKey.value++
  loadCounts()
}

const pwdVisible = ref(false)
const pwd1 = ref('')
const pwd2 = ref('')

async function savePassword() {
  if (pwd1.value.length < 6) return ElMessage.warning('密码至少 6 位')
  if (pwd1.value !== pwd2.value) return ElMessage.warning('两次输入不一致')
  await put('/me/password', { password: pwd1.value })
  ElMessage.success('密码已修改')
  pwdVisible.value = false
  pwd1.value = pwd2.value = ''
}

async function onCommand(cmd) {
  if (cmd === 'password') pwdVisible.value = true
  if (cmd === 'logout') {
    await ElMessageBox.confirm('确定退出登录吗？', '提示', { confirmButtonText: '退出', cancelButtonText: '取消' })
    auth.clear()
    router.replace({ name: 'login' })
  }
}

watch(collapsed, (v) => localStorage.setItem('mxw_side_collapsed', v ? '1' : '0'))
</script>

<style scoped lang="scss">
.shell {
  display: flex;
  min-height: 100vh;
}

.side {
  position: sticky;
  top: 0;
  height: 100vh;
  width: 228px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  padding: 18px 12px;
  background: rgba(255, 255, 255, 0.82);
  backdrop-filter: saturate(180%) blur(20px);
  border-right: 1px solid var(--separator);
  transition: width 0.3s var(--ease);
  z-index: 10;
}

.side.collapsed {
  width: 72px;
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 0 6px 22px;
}

.logo {
  width: 44px;
  height: 44px;
  flex-shrink: 0;
  object-fit: contain;
}

.brand-name {
  font-size: 17px;
  font-weight: 700;
}

.brand-sub {
  font-size: 12px;
  color: var(--label-2);
}

.nav {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 2px;
  overflow-y: auto;
}

.nav-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 12px;
  height: 42px;
  padding: 0 14px;
  border-radius: 10px;
  color: #3a3a3c;
  font-size: 14px;
  white-space: nowrap;
  transition: background 0.2s, color 0.2s;
}

.collapsed .nav-item {
  justify-content: center;
  padding: 0;
}

.nav-item:hover {
  background: rgba(118, 118, 128, 0.08);
}

.nav-item.active {
  background: #fff4e6;
  color: #e07f00;
  font-weight: 600;
}

.nav-badge {
  margin-left: auto;
  min-width: 20px;
  height: 20px;
  padding: 0 6px;
  border-radius: 10px;
  background: #ff3b30;
  color: #fff;
  font-size: 12px;
  font-weight: 600;
  line-height: 20px;
  text-align: center;
}

.collapse-btn {
  height: 38px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--label-2);
  cursor: pointer;
}

.collapse-btn:hover {
  background: rgba(118, 118, 128, 0.08);
}

.main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.topbar {
  position: sticky;
  top: 0;
  z-index: 9;
  height: 60px;
  padding: 0 28px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: rgba(242, 242, 247, 0.8);
  backdrop-filter: saturate(180%) blur(20px);
  border-bottom: 1px solid var(--separator);
}

.crumb {
  font-size: 15px;
  font-weight: 600;
}

.top-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.me {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 4px 8px 4px 4px;
  border-radius: 22px;
  cursor: pointer;
  outline: none;
}

.me:hover {
  background: rgba(118, 118, 128, 0.08);
}

.me-avatar {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: linear-gradient(135deg, #5ac8fa, #007aff);
  color: #fff;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
}

.me-name {
  font-size: 13px;
  font-weight: 600;
  line-height: 1.2;
}

.me-role {
  font-size: 12px;
  color: var(--label-2);
}

.content {
  padding: 24px 28px 40px;
  max-width: 1440px;
  width: 100%;
}

.page-enter-active,
.page-leave-active {
  transition: opacity 0.2s var(--ease);
}

.page-enter-from {
  opacity: 0;
}

.page-leave-to {
  opacity: 0;
}
</style>
