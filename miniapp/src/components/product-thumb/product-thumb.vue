<template>
  <view class="thumb" :style="{ width: size + 'rpx', height: size + 'rpx', borderRadius: radius + 'rpx', background: bg }">
    <image v-if="src" class="img" :src="src" mode="aspectFill" lazy-load />
    <text v-else class="char" :style="{ fontSize: size * 0.4 + 'rpx' }">{{ (name || '馒').slice(0, 1) }}</text>
  </view>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  src: String,
  name: String,
  size: { type: Number, default: 150 },
  radius: { type: Number, default: 24 },
})

// 没有商品图时，按名称生成柔和的暖色渐变占位
const PALETTE = [
  ['#FFE8C7', '#FFC98A'],
  ['#FFF1D6', '#FFD79A'],
  ['#FCE3D4', '#F9B996'],
  ['#EFE6D8', '#DCC7A6'],
  ['#E9F3E1', '#C3DFAE'],
  ['#EDE4F7', '#CDB8EC'],
]
const bg = computed(() => {
  if (props.src) return '#F2F2F7'
  const code = [...(props.name || '')].reduce((s, c) => s + c.charCodeAt(0), 0)
  const [a, b] = PALETTE[code % PALETTE.length]
  return `linear-gradient(135deg, ${a}, ${b})`
})
</script>

<style lang="scss" scoped>
.thumb {
  position: relative;
  overflow: hidden;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}

.img {
  width: 100%;
  height: 100%;
}

.char {
  font-weight: 700;
  color: rgba(120, 72, 20, 0.55);
}
</style>
