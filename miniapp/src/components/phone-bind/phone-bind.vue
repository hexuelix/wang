<template>
  <view v-if="show" class="mask" @tap="close" @touchmove.stop.prevent>
    <view class="sheet" @tap.stop>
      <view class="sheet-icon">📱</view>
      <view class="sheet-title">{{ title }}</view>
      <view class="sheet-desc muted">{{ desc }}</view>

      <!-- 微信手机号快速验证：必须由用户点击按钮触发 -->
      <block v-if="wxEnabled && !manual">
        <button class="btn wx-btn" open-type="getPhoneNumber" :disabled="binding" @getphonenumber="onWxPhone">
          微信手机号一键授权
        </button>
        <view class="link" @tap="manual = true">手动输入手机号</view>
      </block>

      <block v-else>
        <view class="input-wrap">
          <input v-model="phone" type="number" maxlength="11" placeholder="请输入 11 位手机号" placeholder-class="placeholder"
                 :focus="show" @confirm="onManual" />
        </view>
        <view class="btn" :class="{ disabled: binding }" hover-class="scale-pressed" @tap="onManual">确认绑定</view>
        <view v-if="wxEnabled" class="link" @tap="manual = false">使用微信手机号</view>
      </block>

      <view class="skip muted" @tap="close">{{ skipText }}</view>
    </view>
  </view>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { post } from '@/api/request'
import { useUserStore } from '@/store/user'
import { haptic, toast } from '@/utils'

const props = defineProps({
  show: { type: Boolean, default: false },
  title: { type: String, default: '绑定手机号' },
  desc: { type: String, default: '用于配送联系和订单通知' },
  skipText: { type: String, default: '暂不绑定' },
})
const emit = defineEmits(['update:show', 'done', 'skip'])

const userStore = useUserStore()
const wxEnabled = computed(() => userStore.config.wx_enabled)
const manual = ref(false)
const phone = ref('')
const binding = ref(false)

watch(
  () => props.show,
  (v) => {
    if (v) phone.value = userStore.user?.phone || ''
  },
)

async function bind(data) {
  if (binding.value) return
  binding.value = true
  try {
    const u = await post('/api/auth/phone', data)
    userStore.user = { ...userStore.user, ...u }
    haptic()
    toast('手机号已绑定', 'success')
    emit('update:show', false)
    emit('done', u)
  } finally {
    binding.value = false
  }
}

function onWxPhone(e) {
  // 用户拒绝、或微信接口不可用（如额度用完）时没有 code，改为手动输入
  if (!e.detail.code) {
    if (!/deny/.test(e.detail.errMsg || '')) manual.value = true
    return
  }
  bind({ code: e.detail.code }).catch(() => (manual.value = true))
}

function onManual() {
  if (!/^1\d{10}$/.test(phone.value)) return toast('请输入正确的手机号')
  bind({ phone: phone.value }).catch(() => {})
}

function close() {
  emit('update:show', false)
  emit('skip')
}
</script>

<style lang="scss" scoped>
.mask {
  position: fixed;
  inset: 0;
  z-index: 100;
  display: flex;
  align-items: flex-end;
  background: rgba(0, 0, 0, 0.4);
  animation: fade 0.2s;
}

.sheet {
  width: 100%;
  padding: 56rpx 48rpx calc(32rpx + env(safe-area-inset-bottom));
  border-radius: $radius-lg $radius-lg 0 0;
  background: $bg-card;
  text-align: center;
  animation: up 0.3s $ease;
}

.sheet-icon {
  font-size: 88rpx;
}

.sheet-title {
  margin-top: 16rpx;
  font-size: 40rpx;
  font-weight: 700;
}

.sheet-desc {
  margin: 12rpx 0 48rpx;
  font-size: 28rpx;
}

.wx-btn {
  width: 100%;
  margin: 0;
  border: none;
  line-height: 100rpx;
  background: $green;
}

.wx-btn::after {
  border: none;
}

.input-wrap {
  margin-bottom: 28rpx;
  padding: 0 28rpx;
  height: 100rpx;
  border-radius: 24rpx;
  background: $fill;
  display: flex;
  align-items: center;
}

.input-wrap input {
  flex: 1;
  font-size: 34rpx;
  text-align: left;
}

.link {
  margin-top: 28rpx;
  color: $blue;
  font-size: 28rpx;
}

.skip {
  margin-top: 28rpx;
  font-size: 28rpx;
}

@keyframes fade {
  from { opacity: 0; }
}

@keyframes up {
  from { transform: translateY(100%); }
}
</style>
