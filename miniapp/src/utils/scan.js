import { parseToken, toast } from '@/utils'

/** 扫一扫：发货单码 → 司机接单；签收码 → 收货人签字；库存码 → 仓管员出入库 */
export function scanAny() {
  uni.scanCode({
    scanType: ['qrCode', 'wxCode'],
    success: (r) => {
      const text = r.path || r.result || ''
      if (text.includes('MXW:STOCK:') || text.includes('pages/warehouse/item')) {
        const token = parseToken(text, 'STOCK')
        if (!token) return toast('无法识别的二维码')
        return uni.navigateTo({ url: `/pages/warehouse/item?t=${token}` })
      }
      const sign = text.includes('MXW:SIGN:') || text.includes('pages/sign/index')
      const token = parseToken(text, sign ? 'SIGN' : 'SHIP')
      if (!token) return toast('无法识别的二维码')
      uni.navigateTo({ url: sign ? `/pages/sign/index?t=${token}` : `/pages/driver/entry?t=${token}` })
    },
  })
}

/** 仓管员连续扫码：在出入库页里扫下一个物品时替换当前页，避免页面栈越叠越深 */
export function scanStock({ replace = false } = {}) {
  uni.scanCode({
    scanType: ['qrCode', 'wxCode'],
    success: (r) => {
      const token = parseToken(r.path || r.result || '', 'STOCK')
      if (!token) return toast('不是库存二维码')
      const url = `/pages/warehouse/item?t=${token}`
      replace ? uni.redirectTo({ url }) : uni.navigateTo({ url })
    },
  })
}
