/** 分 → 元字符串 */
export const money = (cent) => ((cent || 0) / 100).toFixed(2)
/** 元 → 分 */
export const toCent = (yuan) => Math.round(Number(yuan || 0) * 100)
/** 分 → 元数字（表单用） */
export const toYuan = (cent) => (cent == null ? null : Number(((cent || 0) / 100).toFixed(2)))

export const ORDER_STATUS = [
  { value: 'pending_pay', label: '待支付', type: 'danger' },
  { value: 'pending_produce', label: '待生产', type: 'warning' },
  { value: 'producing', label: '生产中', type: 'warning' },
  { value: 'pending_ship', label: '待发货', type: 'primary' },
  { value: 'shipping', label: '配送中', type: 'primary' },
  { value: 'completed', label: '已完成', type: 'success' },
  { value: 'cancelled', label: '已取消', type: 'info' },
]
export const orderStatusType = (s) => ORDER_STATUS.find((x) => x.value === s)?.type || 'info'

export const PAY_STATUS_TYPE = {
  unpaid: 'danger',
  reviewing: 'warning',
  paid: 'success',
  monthly: 'primary',
  refunding: 'warning',
  refunded: 'info',
}

export const SHIP_STATUS = [
  { value: 'pending', label: '待发货', type: 'warning' },
  { value: 'departed', label: '已发车', type: 'primary' },
  { value: 'in_transit', label: '运输中', type: 'primary' },
  { value: 'signed', label: '已签收', type: 'success' },
]
export const shipStatusType = (s) => SHIP_STATUS.find((x) => x.value === s)?.type || 'info'

export const SHIP_MODES = [
  { value: 'own', label: '自有车辆' },
  { value: 'ymm', label: '运满满' },
  { value: 'pickup', label: '客户自提' },
]

export const STOCK_STATUS = [
  { value: 'normal', label: '现货', type: 'success' },
  { value: 'low', label: '库存紧张', type: 'warning' },
  { value: 'out', label: '缺货', type: 'danger' },
]

export function dateStr(d = new Date()) {
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

/** 收款记录的方式（月结订单结算时按实际到账方式记录） */
export const PAYMENT_METHODS = [
  { value: 'wechat', label: '微信支付' },
  { value: 'transfer', label: '对公转账' },
  { value: 'cash', label: '现金/其他' },
]

/** 日期范围选择器的快捷项：日 / 周 / 月 */
export const PERIOD_SHORTCUTS = [
  { text: '今天', value: () => [new Date(), new Date()] },
  {
    text: '本周',
    value: () => {
      const d = new Date()
      return [new Date(d.getFullYear(), d.getMonth(), d.getDate() - ((d.getDay() + 6) % 7)), d]
    },
  },
  { text: '本月', value: () => [new Date(new Date().getFullYear(), new Date().getMonth(), 1), new Date()] },
  {
    text: '上月',
    value: () => {
      const d = new Date()
      return [new Date(d.getFullYear(), d.getMonth() - 1, 1), new Date(d.getFullYear(), d.getMonth(), 0)]
    },
  },
  { text: '近 30 天', value: () => [new Date(Date.now() - 29 * 86400000), new Date()] },
]
