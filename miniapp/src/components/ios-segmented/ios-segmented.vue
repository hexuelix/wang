<template>
  <view class="seg">
    <view
      class="thumb"
      :style="{ width: `calc((100% - 8rpx) / ${items.length})`, transform: `translateX(${index * 100}%)` }"
    />
    <view
      v-for="(item, i) in items"
      :key="i"
      class="seg-item"
      :class="{ active: i === index }"
      @tap="select(i)"
    >
      {{ item.label }}
    </view>
  </view>
</template>

<script setup>
import { computed } from 'vue'
import { haptic } from '@/utils'

const props = defineProps({
  items: { type: Array, required: true },
  modelValue: { type: [String, Number], default: '' },
})
const emit = defineEmits(['update:modelValue', 'change'])

const index = computed(() => Math.max(0, props.items.findIndex((i) => i.value === props.modelValue)))

function select(i) {
  if (i === index.value) return
  haptic()
  emit('update:modelValue', props.items[i].value)
  emit('change', props.items[i].value)
}
</script>

<style lang="scss" scoped>
.seg {
  position: relative;
  display: flex;
  padding: 4rpx;
  border-radius: 18rpx;
  background: $fill;
}

.thumb {
  position: absolute;
  top: 4rpx;
  bottom: 4rpx;
  left: 4rpx;
  border-radius: 14rpx;
  background: #fff;
  box-shadow: 0 6rpx 16rpx rgba(0, 0, 0, 0.12), 0 6rpx 2rpx rgba(0, 0, 0, 0.04);
  transition: transform 0.3s $ease;
}

.seg-item {
  position: relative;
  flex: 1;
  height: 60rpx;
  line-height: 60rpx;
  text-align: center;
  font-size: 26rpx;
  font-weight: 500;
  color: $label;
  transition: font-weight 0.2s;
}

.seg-item.active {
  font-weight: 600;
}
</style>
