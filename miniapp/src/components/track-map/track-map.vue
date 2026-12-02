<template>
  <map
    class="track-map"
    :style="{ height: height + 'rpx' }"
    :latitude="center.latitude"
    :longitude="center.longitude"
    :scale="14"
    :markers="markers"
    :polyline="polyline"
    :include-points="fitPoints"
    :show-location="showLocation"
    @tap="$emit('tap')"
  />
</template>

<script setup>
import { computed, ref, watch } from 'vue'

/**
 * 运输地图：轨迹线 + 司机实时位置 + 配送点。
 * path: [[lat, lng], ...] 按时间顺序；driver: { lat, lng, label }；stops: [{ lat, lng, label, done }]
 */
const props = defineProps({
  path: { type: Array, default: () => [] },
  driver: { type: Object, default: null },
  stops: { type: Array, default: () => [] },
  height: { type: Number, default: 400 },
  showLocation: { type: Boolean, default: false },
})
defineEmits(['tap'])

const pt = ([lat, lng]) => ({ latitude: lat, longitude: lng })
const has = (p) => p && p.lat != null && p.lng != null

const validStops = computed(() => props.stops.filter(has))

const polyline = computed(() =>
  props.path.length < 2
    ? []
    : [{ points: props.path.map(pt), color: '#007AFFE6', width: 6, arrowLine: true, borderColor: '#FFFFFF', borderWidth: 2 }],
)

const markers = computed(() => {
  const list = []
  // 配送点不多时常显名称，多了点击再显示，避免互相遮挡
  const display = validStops.value.length <= 5 ? 'ALWAYS' : 'BYCLICK'
  validStops.value.forEach((s, i) => {
    list.push({
      id: 100 + i,
      latitude: s.lat,
      longitude: s.lng,
      iconPath: s.done ? '/static/map/stop-done.png' : '/static/map/stop.png',
      width: 27,
      height: 36,
      anchor: { x: 0.5, y: 1 },
      callout: s.label ? { content: s.label, display, fontSize: 12, color: '#1C1C1E', bgColor: '#FFFFFF', padding: 6, borderRadius: 8 } : undefined,
    })
  })
  if (props.path.length > 1) {
    list.push({ id: 2, ...pt(props.path[0]), iconPath: '/static/map/start.png', width: 14, height: 14, anchor: { x: 0.5, y: 0.5 } })
  }
  if (has(props.driver)) {
    list.push({
      id: 1,
      latitude: props.driver.lat,
      longitude: props.driver.lng,
      iconPath: '/static/map/driver.png',
      width: 30,
      height: 30,
      anchor: { x: 0.5, y: 0.5 },
      zIndex: 10,
      callout: props.driver.label
        ? { content: props.driver.label, display: 'ALWAYS', fontSize: 12, color: '#FFFFFF', bgColor: '#007AFF', padding: 6, borderRadius: 8 }
        : undefined,
    })
  }
  return list
})

const allPoints = computed(() => [
  ...props.path.map(pt),
  ...validStops.value.map((s) => ({ latitude: s.lat, longitude: s.lng })),
  ...(has(props.driver) ? [{ latitude: props.driver.lat, longitude: props.driver.lng }] : []),
])

const center = computed(() => allPoints.value[allPoints.value.length - 1] || { latitude: 31.82, longitude: 117.23 })

// 只在点数变化时重新缩放到全部可见，避免定时刷新打断用户手动缩放 / 拖动
const fitPoints = ref([])
watch(
  () => `${props.path.length}|${validStops.value.length}|${has(props.driver)}`,
  () => {
    fitPoints.value = allPoints.value
  },
  { immediate: true },
)
</script>

<style lang="scss" scoped>
.track-map {
  display: block;
  width: 100%;
}
</style>
