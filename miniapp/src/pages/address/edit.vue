<template>
  <view class="page has-bar">
    <view class="group top">
      <view class="cell">
        <text class="cell-label">收货人</text>
        <input v-model="form.name" placeholder="姓名" placeholder-class="placeholder" maxlength="20" />
      </view>
      <view class="cell">
        <text class="cell-label">手机号</text>
        <input v-model="form.phone" type="number" maxlength="11" placeholder="11 位手机号" placeholder-class="placeholder" />
      </view>
      <picker mode="region" :value="regionArr" @change="onRegion">
        <view class="cell" hover-class="cell-pressed">
          <text class="cell-label">所在地区</text>
          <text class="input" :class="{ placeholder: !form.region }">{{ form.region || '省 / 市 / 区' }}</text>
          <view class="chevron" />
        </view>
      </picker>
      <view class="cell">
        <text class="cell-label">详细地址</text>
        <input v-model="form.detail" placeholder="街道、门牌号、单位名称" placeholder-class="placeholder" maxlength="100" />
      </view>
    </view>

    <view class="group">
      <view class="cell" hover-class="cell-pressed" @tap="pickOnMap">
        <view class="cell-icon" style="background: #34c759">⌖</view>
        <text class="cell-title">在地图上选择位置</text>
        <text class="cell-value small">{{ form.lat ? '已定位' : '方便司机导航' }}</text>
        <view class="chevron" />
      </view>
      <view class="cell">
        <text class="cell-title">设为默认地址</text>
        <switch :checked="form.is_default" color="#34C759" @change="(e) => (form.is_default = e.detail.value)" />
      </view>
    </view>

    <view v-if="id" class="group">
      <view class="cell del" hover-class="cell-pressed" @tap="remove">删除地址</view>
    </view>

    <view class="bottom-bar">
      <view class="btn flex1" hover-class="scale-pressed" @tap="save">保存</view>
    </view>
  </view>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { del, get, post, put } from '@/api/request'
import { confirm, toast } from '@/utils'

const id = ref(0)
const form = reactive({ name: '', phone: '', region: '', detail: '', lat: null, lng: null, is_default: false })
const regionArr = computed(() => (form.region ? form.region.split(' ').filter(Boolean) : []))

onLoad(async (q) => {
  if (!q.id) return
  id.value = +q.id
  const a = (await get('/api/addresses')).find((x) => x.id === id.value)
  if (a) Object.assign(form, a)
})

function onRegion(e) {
  form.region = e.detail.value.join(' ') + ' '
}

function pickOnMap() {
  uni.chooseLocation({
    latitude: form.lat || undefined,
    longitude: form.lng || undefined,
    success: (r) => {
      form.lat = r.latitude
      form.lng = r.longitude
      if (!form.detail) form.detail = `${r.address || ''}${r.name || ''}`
    },
  })
}

async function save() {
  if (!form.name.trim()) return toast('请填写收货人')
  if (!/^1\d{10}$/.test(form.phone)) return toast('请填写正确的手机号')
  if (!form.detail.trim()) return toast('请填写详细地址')
  const data = { ...form, region: form.region.trim() ? form.region : '' }
  if (id.value) await put(`/api/addresses/${id.value}`, data)
  else await post('/api/addresses', data)
  toast('已保存', 'success')
  setTimeout(() => uni.navigateBack(), 500)
}

async function remove() {
  if (!(await confirm('确定删除这个地址吗？', { confirmText: '删除', danger: true }))) return
  await del(`/api/addresses/${id.value}`)
  uni.navigateBack()
}
</script>

<style lang="scss" scoped>
.top {
  margin-top: 24rpx;
}

.del {
  justify-content: center;
  color: $red;
}
</style>
