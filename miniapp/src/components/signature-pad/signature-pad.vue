<template>
  <view class="pad-wrap" :style="{ height: height + 'rpx' }">
    <canvas
      :id="canvasId"
      :canvas-id="canvasId"
      type="2d"
      class="pad"
      disable-scroll
      @touchstart="onStart"
      @touchmove="onMove"
      @touchend="onEnd"
    />
    <view v-if="empty" class="hint">
      <text>{{ placeholder }}</text>
    </view>
    <view class="baseline" />
    <view v-if="!empty" class="clear" hover-class="pressed" @tap="clear">清除</view>
  </view>
</template>

<script setup>
import { getCurrentInstance, onMounted, ref } from 'vue'

defineProps({
  height: { type: Number, default: 360 },
  placeholder: { type: String, default: '请在此处手写签名' },
})
const emit = defineEmits(['change'])

const instance = getCurrentInstance()
const canvasId = `sig_${Math.random().toString(36).slice(2, 9)}`
const empty = ref(true)

let canvas = null
let ctx = null
let width = 0
let heightPx = 0
let rect = { left: 0, top: 0 }
let last = null
let lastMid = null

function setup() {
  return new Promise((resolve) => {
    uni
      .createSelectorQuery()
      .in(instance.proxy)
      .select(`#${canvasId}`)
      .fields({ node: true, size: true, rect: true })
      .exec((res) => {
        const info = res && res[0]
        if (!info || !info.node) return resolve(false)
        canvas = info.node
        width = info.width
        heightPx = info.height
        rect = { left: info.left, top: info.top }
        ctx = canvas.getContext('2d')
        // 小程序的 2d canvas 需要手动按像素比放大；H5 由 uni-app 自动处理
        // #ifdef MP
        const dpr = uni.getWindowInfo().pixelRatio || 2
        canvas.width = width * dpr
        canvas.height = heightPx * dpr
        ctx.scale(dpr, dpr)
        // #endif
        paintBackground()
        resolve(true)
      })
  })
}

function paintBackground() {
  ctx.fillStyle = '#ffffff'
  ctx.fillRect(0, 0, width, heightPx)
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'
  ctx.strokeStyle = '#111111'
  ctx.lineWidth = 3
}

function point(e) {
  const t = e.touches[0] || e.changedTouches[0]
  // 小程序 canvas 触摸事件自带相对坐标 x/y；H5 用 clientX 换算
  if (t.x !== undefined) return { x: t.x, y: t.y }
  return { x: t.clientX - rect.left, y: t.clientY - rect.top }
}

async function onStart(e) {
  if (!ctx) await setup()
  if (!ctx) return
  last = point(e)
  lastMid = last
  ctx.beginPath()
  ctx.arc(last.x, last.y, 1.5, 0, Math.PI * 2)
  ctx.fillStyle = '#111111'
  ctx.fill()
}

function onMove(e) {
  if (!ctx || !last) return
  const p = point(e)
  // 二次贝塞尔平滑笔迹
  const mid = { x: (last.x + p.x) / 2, y: (last.y + p.y) / 2 }
  ctx.beginPath()
  ctx.moveTo(lastMid.x, lastMid.y)
  ctx.quadraticCurveTo(last.x, last.y, mid.x, mid.y)
  ctx.stroke()
  last = p
  lastMid = mid
  if (empty.value) {
    empty.value = false
    emit('change', false)
  }
}

function onEnd() {
  last = null
}

function clear() {
  if (!ctx) return
  ctx.clearRect(0, 0, width, heightPx)
  paintBackground()
  empty.value = true
  emit('change', true)
}

/** 导出签名图片的临时路径 */
function exportImage() {
  return new Promise((resolve, reject) => {
    if (!canvas || empty.value) return reject(new Error('empty'))
    // #ifdef H5
    fetch(canvas.toDataURL('image/png'))
      .then((r) => r.blob())
      .then((blob) => resolve(URL.createObjectURL(blob)), reject)
    return
    // #endif
    uni.canvasToTempFilePath(
      { canvas, fileType: 'png', success: (r) => resolve(r.tempFilePath), fail: reject },
      instance.proxy,
    )
  })
}

onMounted(() => setTimeout(setup, 300))

defineExpose({ clear, exportImage, isEmpty: () => empty.value })
</script>

<style lang="scss" scoped>
.pad-wrap {
  position: relative;
  width: 100%;
  border-radius: $radius;
  overflow: hidden;
  background: #fff;
}

.pad {
  width: 100%;
  height: 100%;
}

.hint {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  color: $label-3;
  font-size: 34rpx;
  letter-spacing: 4rpx;
  pointer-events: none;
}

.baseline {
  position: absolute;
  left: 48rpx;
  right: 48rpx;
  bottom: 72rpx;
  border-bottom: 2rpx dashed rgba(60, 60, 67, 0.18);
  pointer-events: none;
}

.clear {
  position: absolute;
  right: 20rpx;
  top: 20rpx;
  padding: 8rpx 22rpx;
  border-radius: 30rpx;
  background: $fill;
  color: $label-2;
  font-size: 24rpx;
}
</style>
