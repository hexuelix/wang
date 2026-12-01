<template>
  <div class="login">
    <div class="glow g1" />
    <div class="glow g2" />
    <div class="panel fade-in">
      <div class="logo">馒</div>
      <h1>馒小皖管理后台</h1>
      <p class="muted">订单 · 生产 · 物流 · 客户</p>
      <el-form class="form" size="large" @submit.prevent="submit">
        <el-form-item>
          <el-input v-model="phone" placeholder="手机号" maxlength="11" prefix-icon="Iphone" clearable />
        </el-form-item>
        <el-form-item>
          <el-input v-model="password" type="password" placeholder="密码" prefix-icon="Lock" show-password @keyup.enter="submit" />
        </el-form-item>
        <el-button type="primary" class="submit" :loading="loading" native-type="submit">登录</el-button>
      </el-form>
    </div>
    <div class="foot muted">© 安徽馒小皖食品</div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { auth, post } from '@/api'

const router = useRouter()
const route = useRoute()
const phone = ref('')
const password = ref('')
const loading = ref(false)

async function submit() {
  if (!phone.value || !password.value) return ElMessage.warning('请输入手机号和密码')
  loading.value = true
  try {
    auth.save(await post('/admin/login', { phone: phone.value, password: password.value }))
    router.replace(route.query.redirect || '/dashboard')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped lang="scss">
.login {
  position: relative;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  background: #f2f2f7;
}

.glow {
  position: absolute;
  border-radius: 50%;
  filter: blur(80px);
  opacity: 0.55;
}

.g1 {
  width: 520px;
  height: 520px;
  background: #ffc46b;
  top: -160px;
  left: -120px;
}

.g2 {
  width: 460px;
  height: 460px;
  background: #ffd9e0;
  bottom: -160px;
  right: -100px;
}

.panel {
  position: relative;
  width: 400px;
  padding: 44px 40px 36px;
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.72);
  backdrop-filter: saturate(180%) blur(30px);
  box-shadow: 0 30px 80px rgba(0, 0, 0, 0.08);
  text-align: center;
}

.logo {
  width: 68px;
  height: 68px;
  margin: 0 auto 18px;
  border-radius: 18px;
  background: linear-gradient(140deg, #ffb340, #ff9500 60%, #ff7a00);
  color: #fff;
  font-size: 36px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 12px 28px rgba(255, 149, 0, 0.35);
}

h1 {
  margin: 0;
  font-size: 24px;
}

p {
  margin: 6px 0 28px;
}

.form :deep(.el-input__wrapper) {
  border-radius: 12px;
  background: rgba(118, 118, 128, 0.08);
  box-shadow: none;
}

.form :deep(.el-input__wrapper.is-focus) {
  box-shadow: 0 0 0 2px var(--el-color-primary-light-5);
  background: #fff;
}

.submit {
  width: 100%;
  height: 48px;
  margin-top: 6px;
  border-radius: 12px;
  font-size: 16px;
}

.foot {
  position: absolute;
  bottom: 24px;
  font-size: 12px;
}
</style>
