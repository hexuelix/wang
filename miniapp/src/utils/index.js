/** 分 → 元字符串 */
export function money(cent) {
  return ((cent || 0) / 100).toFixed(2)
}

export function toast(title, icon = 'none') {
  uni.showToast({ title, icon })
}

export function confirm(content, { title = '', confirmText = '确定', danger = false } = {}) {
  return new Promise((resolve) => {
    uni.showModal({
      title,
      content,
      confirmText,
      confirmColor: danger ? '#FF3B30' : '#FF9500',
      cancelColor: '#8E8E93',
      success: (r) => resolve(r.confirm),
    })
  })
}

export function call(phone) {
  // 去掉展示用的括号、空格、横杠，如 (0556) 588 2199 → 05565882199
  if (phone) uni.makePhoneCall({ phoneNumber: phone.replace(/[^\d+]/g, ''), fail: () => {} })
}

export function copy(text) {
  uni.setClipboardData({ data: text })
}

export function haptic() {
  uni.vibrateShort({ type: 'light', fail: () => {} })
}

export function getLocation() {
  return new Promise((resolve) => {
    uni.getLocation({
      type: 'gcj02',
      success: (r) => resolve({ lat: r.latitude, lng: r.longitude }),
      fail: () => resolve({ lat: null, lng: null }),
    })
  })
}

export function openMap({ lat, lng, name, address }) {
  if (lat == null || lng == null) {
    copy(address)
    toast('地址已复制，可粘贴到地图导航')
    return
  }
  uni.openLocation({ latitude: lat, longitude: lng, name, address, scale: 16 })
}

export function chooseImages(count = 9, sourceType = ['camera', 'album']) {
  return new Promise((resolve) => {
    uni.chooseMedia({
      count,
      mediaType: ['image'],
      sourceType,
      sizeType: ['compressed'],
      success: (r) => resolve(r.tempFiles.map((f) => f.tempFilePath)),
      fail: () => resolve([]),
    })
  })
}

export function dateStr(d) {
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

/**
 * 解析扫码结果 / 页面参数里的令牌。
 * 支持：小程序码 scene（t=xxx）、扫码结果 path、开发用普通二维码 MXW:SHIP:xxx。
 */
export function parseToken(input, kind = 'SHIP') {
  if (!input) return ''
  const s = decodeURIComponent(String(input))
  const plain = s.match(new RegExp(`MXW:${kind}:([\\w-]+)`))
  if (plain) return plain[1]
  const scene = s.match(/(?:^|[?&=])t=([\w-]+)/)
  if (scene) return scene[1]
  return ''
}

export const ORDER_TABS = [
  { label: '全部', value: '' },
  { label: '待支付', value: 'pending_pay' },
  { label: '生产中', value: 'pending_produce,producing,pending_ship' },
  { label: '配送中', value: 'shipping' },
  { label: '已完成', value: 'completed' },
]

export const STATUS_COLOR = {
  pending_pay: 'red',
  pending_produce: 'tint',
  producing: 'tint',
  pending_ship: 'tint',
  shipping: 'blue',
  completed: 'green',
  cancelled: '',
}
