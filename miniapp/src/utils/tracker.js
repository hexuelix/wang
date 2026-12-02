import { ref } from 'vue'
import { post } from '@/api/request'
import { getLocation } from '@/utils'

/**
 * 司机运输中持续上报位置。
 * 优先后台持续定位（切到导航 / 锁屏也能上报）→ 前台持续定位 → 定时 getLocation。
 * 与页面解耦：离开运输任务页继续上报，后端返回 ok=false（已全部签收）时自动停止。
 */
const SEND_MS = 15000 // 持续定位：每 15 秒发送一次最新位置
const POLL_MS = 60000 // 兜底：getLocation 有频率限制，每分钟一次

export const lastReport = ref('')
let sid = 0
let mode = '' // background / foreground / poll
let latest = null
let timer = null

function onChange(r) {
  latest = { lat: r.latitude, lng: r.longitude }
}

function startUpdate(api) {
  return new Promise((resolve) => {
    if (!uni[api]) return resolve(false)
    uni[api]({ type: 'gcj02', success: () => resolve(true), fail: () => resolve(false) })
  })
}

async function tick() {
  if (mode === 'poll') {
    const loc = await getLocation()
    if (loc.lat != null) latest = loc
  }
  if (!latest || !sid) return
  const id = sid
  const r = await post(`/api/driver/shipments/${id}/location`, latest, { silent: true }).catch(() => null)
  if (id !== sid) return
  if (r?.ok === false) return stopTracking()
  if (r) {
    const d = new Date()
    lastReport.value = `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
  }
}

export async function startTracking(shipmentId) {
  if (sid === Number(shipmentId)) return
  stopTracking()
  const id = (sid = Number(shipmentId))
  let m = 'poll'
  if (await startUpdate('startLocationUpdateBackground')) m = 'background'
  else if (await startUpdate('startLocationUpdate')) m = 'foreground'
  // 等待授权期间已被停止或切换
  if (id !== sid) {
    if (m !== 'poll' && !sid) uni.stopLocationUpdate?.({ fail: () => {} })
    return
  }
  mode = m
  if (mode !== 'poll') {
    uni.onLocationChange(onChange)
    // 先取一次当前位置，不必等第一次回调
    const loc = await getLocation()
    if (loc.lat != null && !latest) latest = loc
  }
  tick()
  timer = setInterval(tick, mode === 'poll' ? POLL_MS : SEND_MS)
}

export function stopTracking() {
  if (!sid) return
  clearInterval(timer)
  timer = null
  if (mode !== 'poll') {
    uni.offLocationChange?.(onChange)
    uni.stopLocationUpdate?.({ fail: () => {} })
  }
  sid = 0
  mode = ''
  latest = null
}
