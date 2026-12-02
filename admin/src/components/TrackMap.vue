<template>
  <div ref="el" class="track-map" />
</template>

<script>
// 未配置 key 时不渲染地图，沿用「在地图中查看」外链
export const TMAP_KEY = import.meta.env.VITE_TMAP_KEY

// SDK 全局只加载一次
let loading = null
function loadTMap() {
  if (window.TMap) return Promise.resolve(window.TMap)
  loading ||= new Promise((resolve, reject) => {
    const s = document.createElement('script')
    s.src = `https://map.qq.com/api/gljs?v=1.exp&key=${TMAP_KEY}`
    s.onload = () => resolve(window.TMap)
    s.onerror = () => {
      loading = null
      reject(new Error('腾讯地图加载失败'))
    }
    document.head.appendChild(s)
  })
  return loading
}
</script>

<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

/**
 * 发货单地图（腾讯地图 GL，与微信小程序同为 GCJ-02 坐标，无需转换）。
 * path: [[lat, lng], ...] 按时间顺序；driver: { lat, lng, label }；stops: [{ lat, lng, label, done }]
 */
const props = defineProps({
  path: { type: Array, default: () => [] },
  driver: { type: Object, default: null },
  stops: { type: Array, default: () => [] },
})

const el = ref(null)
let map = null
let layers = null
let fitted = false

const has = (p) => p && p.lat != null && p.lng != null

function render() {
  const T = window.TMap
  const ll = (lat, lng) => new T.LatLng(lat, lng)
  const stops = props.stops.filter(has)
  layers.line.setGeometries(
    props.path.length > 1 ? [{ id: 'route', styleId: 'route', paths: props.path.map(([a, b]) => ll(a, b)) }] : [],
  )
  const markers = stops.map((s, i) => ({ id: `s${i}`, styleId: s.done ? 'done' : 'stop', position: ll(s.lat, s.lng) }))
  const labels = stops.map((s, i) => ({ id: `s${i}`, styleId: 'stop', position: ll(s.lat, s.lng), content: s.label || '' }))
  if (props.path.length > 1) markers.push({ id: 'start', styleId: 'start', position: ll(...props.path[0]) })
  if (has(props.driver)) {
    markers.push({ id: 'driver', styleId: 'driver', position: ll(props.driver.lat, props.driver.lng) })
    if (props.driver.label) labels.push({ id: 'driver', styleId: 'driver', position: ll(props.driver.lat, props.driver.lng), content: props.driver.label })
  }
  layers.marker.setGeometries(markers)
  layers.label.setGeometries(labels)

  // 首次加载缩放到全部可见；之后定时刷新不打断手动缩放 / 拖动
  if (fitted) return
  const pts = [...props.path, ...stops.map((s) => [s.lat, s.lng]), ...(has(props.driver) ? [[props.driver.lat, props.driver.lng]] : [])]
  if (!pts.length) return
  fitted = true
  const lats = pts.map((p) => p[0])
  const lngs = pts.map((p) => p[1])
  if (pts.length === 1) return map.setCenter(ll(lats[0], lngs[0]))
  map.fitBounds(new T.LatLngBounds(ll(Math.min(...lats), Math.min(...lngs)), ll(Math.max(...lats), Math.max(...lngs))), { padding: 60 })
}

onMounted(async () => {
  const T = await loadTMap()
  if (!el.value) return
  map = new T.Map(el.value, { center: new T.LatLng(31.82, 117.23), zoom: 13, viewMode: '2D' })
  const icon = (src, w, h, ay) => new T.MarkerStyle({ src, width: w, height: h, anchor: { x: w / 2, y: ay } })
  const label = (color, bg, offsetY) =>
    new T.LabelStyle({ color, backgroundColor: bg, size: 12, padding: '3px 6px', borderRadius: 6, offset: { x: 0, y: offsetY } })
  layers = {
    line: new T.MultiPolyline({
      map,
      styles: {
        route: new T.PolylineStyle({ color: '#007AFF', width: 6, borderWidth: 2, borderColor: '#FFFFFF', lineCap: 'round', showArrow: true }),
      },
      geometries: [],
    }),
    marker: new T.MultiMarker({
      map,
      styles: {
        driver: icon('/map/driver.png', 30, 30, 15),
        start: icon('/map/start.png', 14, 14, 7),
        stop: icon('/map/stop.png', 27, 36, 36),
        done: icon('/map/stop-done.png', 27, 36, 36),
      },
      geometries: [],
    }),
    label: new T.MultiLabel({
      map,
      styles: { stop: label('#1C1C1E', '#FFFFFF', -48), driver: label('#FFFFFF', '#007AFF', -28) },
      geometries: [],
    }),
  }
  render()
})

watch(() => [props.path, props.driver, props.stops], () => map && render())

onBeforeUnmount(() => map?.destroy())
</script>

<style scoped>
.track-map {
  height: 320px;
  border-radius: 14px;
  overflow: hidden;
  background: #f2f2f7;
}
</style>
