<template>
  <view class="page has-bar">
    <view v-if="list.length" class="group top">
      <view
        v-for="a in list"
        :key="a.id"
        class="cell addr"
        hover-class="cell-pressed"
        @tap="pick(a)"
      >
        <view class="flex1">
          <view class="row">
            <text class="addr-name">{{ a.name }}</text>
            <text class="muted">{{ a.phone }}</text>
            <text v-if="a.is_default" class="tag tint def">默认</text>
          </view>
          <view class="addr-full">{{ a.full }}</view>
        </view>
        <view class="edit" hover-class="pressed" @tap.stop="edit(a)">编辑</view>
      </view>
    </view>

    <view v-else-if="loaded" class="empty">
      <view class="empty-icon">📍</view>
      <view class="empty-title">还没有收货地址</view>
      <view class="small">添加一个地址，方便我们送货上门</view>
    </view>

    <view class="bottom-bar">
      <view class="btn flex1" hover-class="scale-pressed" @tap="edit()">新增收货地址</view>
    </view>
  </view>
</template>

<script setup>
import { ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import { get } from '@/api/request'

const list = ref([])
const loaded = ref(false)
let selectMode = false

onLoad((q) => {
  selectMode = q.select === '1'
  if (selectMode) uni.setNavigationBarTitle({ title: '选择收货地址' })
})

onShow(async () => {
  list.value = await get('/api/addresses')
  loaded.value = true
})

function pick(a) {
  if (!selectMode) return edit(a)
  uni.$emit('address:selected', a)
  uni.navigateBack()
}

function edit(a) {
  uni.navigateTo({ url: `/pages/address/edit${a ? `?id=${a.id}` : ''}` })
}
</script>

<style lang="scss" scoped>
.top {
  margin-top: 24rpx;
}

.addr {
  padding: 28rpx 32rpx;
}

.addr-name {
  font-size: 32rpx;
  font-weight: 600;
  margin-right: 16rpx;
}

.def {
  margin-left: 12rpx;
}

.addr-full {
  margin-top: 8rpx;
  color: $label-2;
  font-size: 28rpx;
  line-height: 1.5;
}

.edit {
  margin-left: 24rpx;
  padding: 12rpx 0 12rpx 24rpx;
  color: $tint;
  font-size: 28rpx;
}
</style>
