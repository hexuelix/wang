<template>
  <view>
    <!-- 顶部导航：滚动后出现毛玻璃背景和居中小标题 -->
    <view class="nav" :class="{ solid: collapsed }" :style="{ paddingTop: statusBar + 'px' }">
      <view class="nav-bar" :style="{ height: navHeight + 'px' }">
        <text class="nav-title" :class="{ show: collapsed }">{{ title }}</text>
      </view>
    </view>
    <view :style="{ height: statusBar + navHeight + 'px' }" />
    <!-- 大标题 -->
    <view class="large" :style="{ opacity: largeOpacity }">
      <image v-if="logo" class="large-logo" :src="logo" mode="aspectFit" />
      <view class="flex1">
        <view v-if="subtitle" class="subtitle">{{ subtitle }}</view>
        <view class="large-title">{{ title }}</view>
      </view>
      <slot name="right" />
    </view>
    <slot />
  </view>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  title: String,
  subtitle: String,
  logo: String,
  scrollTop: { type: Number, default: 0 },
})

const win = uni.getWindowInfo()
const statusBar = win.statusBarHeight || 20
let navHeight = 44
// #ifdef MP
const menu = uni.getMenuButtonBoundingClientRect()
if (menu && menu.top) navHeight = (menu.top - statusBar) * 2 + menu.height
// #endif

const collapsed = computed(() => props.scrollTop > 36)
const largeOpacity = computed(() => Math.max(0, 1 - props.scrollTop / 60))
</script>

<style lang="scss" scoped>
.nav {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  z-index: 100;
  background: rgba(242, 242, 247, 0);
  transition: background 0.25s;
}

.nav::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 1px;
  background: $separator;
  transform: scaleY(0.5);
  opacity: 0;
  transition: opacity 0.25s;
}

.nav.solid {
  background: rgba(249, 249, 249, 0.86);
  backdrop-filter: saturate(180%) blur(40rpx);
  -webkit-backdrop-filter: saturate(180%) blur(40rpx);
}

.nav.solid::after {
  opacity: 1;
}

.nav-bar {
  display: flex;
  align-items: center;
  justify-content: center;
}

.nav-title {
  font-size: 34rpx;
  font-weight: 600;
  opacity: 0;
  transform: translateY(12rpx);
  transition: all 0.25s $ease;
}

.nav-title.show {
  opacity: 1;
  transform: none;
}

.large {
  display: flex;
  align-items: flex-end;
  padding: 8rpx 32rpx 24rpx;
}

.large-logo {
  width: 108rpx;
  height: 112rpx;
  margin-right: 20rpx;
  flex-shrink: 0;
}

.subtitle {
  font-size: 26rpx;
  color: $label-2;
  font-weight: 500;
  margin-bottom: 4rpx;
}

.large-title {
  font-size: 68rpx;
  font-weight: 700;
  letter-spacing: 0.5rpx;
  line-height: 1.2;
}
</style>
