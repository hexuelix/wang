import { parseToken, toast } from '@/utils'

/** 扫一扫：发货单码 → 司机接单；签收码 → 收货人签字 */
export function scanAny() {
  uni.scanCode({
    scanType: ['qrCode', 'wxCode'],
    success: (r) => {
      const text = r.path || r.result || ''
      const sign = text.includes('MXW:SIGN:') || text.includes('pages/sign/index')
      const token = parseToken(text, sign ? 'SIGN' : 'SHIP')
      if (!token) return toast('无法识别的二维码')
      uni.navigateTo({ url: sign ? `/pages/sign/index?t=${token}` : `/pages/driver/entry?t=${token}` })
    },
  })
}
