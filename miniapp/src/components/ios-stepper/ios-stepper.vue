<template>
  <view class="stepper" @tap.stop>
    <view v-if="modelValue > 0" class="minus-wrap">
      <view class="step-btn minus" hover-class="pressed" :hover-stay-time="80" @tap.stop="change(-1)">
        <view class="bar" />
      </view>
      <text class="num">{{ modelValue }}</text>
    </view>
    <view class="step-btn plus" hover-class="pressed" :hover-stay-time="80" @tap.stop="change(1)">
      <view class="bar" />
      <view class="bar v" />
    </view>
  </view>
</template>

<script setup>
import { haptic } from '@/utils'

const props = defineProps({
  modelValue: { type: Number, default: 0 },
  min: { type: Number, default: 1 },
  max: { type: Number, default: 9999 },
})
const emit = defineEmits(['update:modelValue', 'change'])

function change(delta) {
  let v = props.modelValue + delta
  // 低于起订量时直接归零（移除），从 0 加时直接到起订量
  if (delta < 0 && v < props.min) v = 0
  if (delta > 0 && v < props.min) v = props.min
  if (v > props.max) return
  haptic()
  emit('update:modelValue', v)
  emit('change', v)
}
</script>

<style lang="scss" scoped>
.stepper {
  display: flex;
  align-items: center;
}

.minus-wrap {
  display: flex;
  align-items: center;
  animation: slide-in 0.25s $ease both;
}

@keyframes slide-in {
  from { opacity: 0; transform: translateX(30rpx); }
  to { opacity: 1; transform: none; }
}

.step-btn {
  position: relative;
  width: 52rpx;
  height: 52rpx;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
}

.plus {
  background: $tint;
}

.minus {
  background: $bg-card;
  box-shadow: inset 0 0 0 2rpx $tint;
}

.bar {
  position: absolute;
  width: 22rpx;
  height: 4rpx;
  border-radius: 2rpx;
  background: #fff;
}

.minus .bar {
  background: $tint;
}

.bar.v {
  transform: rotate(90deg);
}

.num {
  min-width: 64rpx;
  text-align: center;
  font-size: 30rpx;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}
</style>
