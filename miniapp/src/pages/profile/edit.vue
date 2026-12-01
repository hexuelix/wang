<template>
  <view class="page has-bar">
    <view class="avatar-wrap">
      <button class="avatar-btn" open-type="chooseAvatar" @chooseavatar="onAvatar">
        <image v-if="form.avatar" :src="form.avatar" class="avatar" mode="aspectFill" />
        <view v-else class="avatar placeholder-avatar">{{ (form.company || form.nickname || '馒').slice(0, 1) }}</view>
        <view class="avatar-edit">编辑</view>
      </button>
    </view>

    <view class="group">
      <view class="cell">
        <text class="cell-label">昵称</text>
        <input v-model="form.nickname" type="nickname" placeholder="微信昵称" placeholder-class="placeholder" maxlength="20" />
      </view>
      <view class="cell">
        <text class="cell-label">单位名称</text>
        <input v-model="form.company" placeholder="如：某某学校食堂" placeholder-class="placeholder" maxlength="40" />
      </view>
      <view class="cell">
        <text class="cell-label">联系人</text>
        <input v-model="form.contact_name" placeholder="姓名" placeholder-class="placeholder" maxlength="20" />
      </view>
    </view>

    <view class="section-title">手机号</view>
    <view class="group">
      <view class="cell">
        <text class="cell-label">手机号</text>
        <input v-model="phone" type="number" maxlength="11" placeholder="11 位手机号" placeholder-class="placeholder" />
        <button
          v-if="userStore.config.wx_enabled"
          class="wx-phone"
          open-type="getPhoneNumber"
          @getphonenumber="onPhone"
        >
          微信授权
        </button>
      </view>
    </view>
    <view class="section-footer">手机号用于配送联系和订单通知</view>

    <view class="bottom-bar">
      <view class="btn flex1" hover-class="scale-pressed" @tap="save">保存</view>
    </view>
  </view>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { post, upload } from '@/api/request'
import { useUserStore } from '@/store/user'
import { toast } from '@/utils'

const userStore = useUserStore()
const form = reactive({ nickname: '', avatar: '', company: '', contact_name: '' })
const phone = ref('')

onLoad(async () => {
  const u = userStore.user || (await userStore.refresh())
  Object.assign(form, { nickname: u.nickname, avatar: u.avatar, company: u.company, contact_name: u.contact_name })
  phone.value = u.phone
})

async function onAvatar(e) {
  const path = e.detail.avatarUrl
  if (!path) return
  form.avatar = await upload(path, 'avatar')
}

async function onPhone(e) {
  if (!e.detail.code) return
  const u = await post('/api/auth/phone', { code: e.detail.code })
  phone.value = u.phone
  toast('已绑定', 'success')
}

async function save() {
  if (phone.value && phone.value !== userStore.user?.phone) {
    await post('/api/auth/phone', { phone: phone.value })
  }
  await userStore.update(form)
  await userStore.refresh()
  toast('已保存', 'success')
  setTimeout(() => uni.navigateBack(), 500)
}
</script>

<style lang="scss" scoped>
.avatar-wrap {
  display: flex;
  justify-content: center;
  padding: 40rpx 0 48rpx;
}

.avatar-btn {
  position: relative;
  padding: 0;
  margin: 0;
  background: transparent;
  line-height: 1;
  border-radius: 50%;
  overflow: hidden;
}

.avatar {
  width: 180rpx;
  height: 180rpx;
  border-radius: 50%;
  display: block;
}

.placeholder-avatar {
  background: linear-gradient(135deg, #ffcc80, #ff9500);
  color: #fff;
  font-size: 72rpx;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
}

.avatar-edit {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 48rpx;
  line-height: 48rpx;
  background: rgba(0, 0, 0, 0.4);
  color: #fff;
  font-size: 22rpx;
}

.wx-phone {
  margin: 0 0 0 16rpx;
  padding: 0 20rpx;
  height: 56rpx;
  line-height: 56rpx;
  border-radius: 28rpx;
  background: $tint-light;
  color: $tint;
  font-size: 24rpx;
}
</style>
