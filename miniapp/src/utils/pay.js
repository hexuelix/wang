import { post } from '@/api/request'
import { confirm, toast } from '@/utils'

/** 发起微信支付。返回 true 表示支付成功。开发模式下后端返回 mock，弹窗模拟。 */
export async function payOrder(orderId) {
  uni.showLoading({ title: '正在支付', mask: true })
  let res
  try {
    res = await post(`/api/orders/${orderId}/pay`, { method: 'wechat' })
  } finally {
    uni.hideLoading()
  }
  if (res.mock) {
    const ok = await confirm('当前为开发模式，未接入微信支付商户号。是否模拟支付成功？', {
      title: '模拟支付',
      confirmText: '支付成功',
    })
    if (!ok) return false
    await post(`/api/orders/${orderId}/mock-paid`)
    toast('支付成功', 'success')
    return true
  }
  return new Promise((resolve) => {
    uni.requestPayment({
      provider: 'wxpay',
      ...res.params,
      success: () => {
        toast('支付成功', 'success')
        resolve(true)
      },
      fail: (err) => {
        if (!String(err.errMsg).includes('cancel')) toast('支付失败，请重试')
        resolve(false)
      },
    })
  })
}
