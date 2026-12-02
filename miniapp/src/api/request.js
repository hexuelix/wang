import { BASE_URL } from '@/config'

const TOKEN_KEY = 'token'
let loginPromise = null

// 开发模式（后端未配置 AppID）用本机随机 ID 模拟 openid
function devOpenid() {
  let id = uni.getStorageSync('dev_openid')
  if (!id) {
    id = Date.now().toString(36) + Math.random().toString(36).slice(2, 10)
    uni.setStorageSync('dev_openid', id)
  }
  return id
}

function wxCode() {
  return new Promise((resolve) => {
    uni.login({ provider: 'weixin', success: (r) => resolve(r.code || ''), fail: () => resolve('') })
  })
}

function errorMessage(data) {
  if (!data) return '请求失败'
  if (typeof data.detail === 'string') return data.detail
  if (Array.isArray(data.detail)) return '请检查填写内容'
  return '请求失败'
}

function raw(method, url, data, token) {
  return new Promise((resolve, reject) => {
    uni.request({
      url: BASE_URL + url,
      method,
      data,
      timeout: 15000,
      header: token ? { Authorization: `Bearer ${token}` } : {},
      success: (res) => {
        if (res.statusCode >= 200 && res.statusCode < 300) resolve(res.data)
        else reject({ status: res.statusCode, message: errorMessage(res.data) })
      },
      fail: () => reject({ status: 0, message: '网络连接失败，请稍后重试' }),
    })
  })
}

export function getToken() {
  return uni.getStorageSync(TOKEN_KEY)
}

export function login(force = false) {
  if (!force && getToken()) return Promise.resolve(null)
  if (!loginPromise) {
    loginPromise = (async () => {
      const code = await wxCode()
      const data = await raw('POST', '/api/auth/wx-login', { code, dev_openid: devOpenid() })
      uni.setStorageSync(TOKEN_KEY, data.token)
      return data
    })().finally(() => {
      loginPromise = null
    })
  }
  return loginPromise
}

/**
 * 统一请求：自动登录、401 自动重新登录重试一次、错误统一 toast。
 * options.silent = true 时不弹出错误提示。
 */
export async function request(method, url, data, options = {}) {
  try {
    await login()
    try {
      return await raw(method, url, data, getToken())
    } catch (e) {
      if (e.status !== 401) throw e
      uni.removeStorageSync(TOKEN_KEY)
      await login(true)
      return await raw(method, url, data, getToken())
    }
  } catch (e) {
    if (!options.silent) uni.showToast({ title: e.message || '请求失败', icon: 'none' })
    throw e
  }
}

export const get = (url, data, options) => request('GET', url, data, options)
export const post = (url, data, options) => request('POST', url, data, options)
export const put = (url, data, options) => request('PUT', url, data, options)
export const del = (url, data, options) => request('DELETE', url, data, options)

/** 上传图片，返回文件 URL */
export async function upload(filePath, folder = 'misc') {
  await login()
  return new Promise((resolve, reject) => {
    uni.uploadFile({
      url: `${BASE_URL}/api/upload?folder=${folder}`,
      filePath,
      name: 'file',
      header: { Authorization: `Bearer ${getToken()}` },
      success: (res) => {
        let body = {}
        try {
          body = JSON.parse(res.data)
        } catch (e) {}
        if (res.statusCode === 200) return resolve(body.url)
        uni.showToast({ title: errorMessage(body), icon: 'none' })
        reject(body)
      },
      fail: (err) => {
        uni.showToast({ title: '上传失败，请重试', icon: 'none' })
        reject(err)
      },
    })
  })
}

// ---------- 仓管员：用后台账号（手机号 + 密码）登录，令牌与微信客户身份分开保存 ----------

const STAFF_TOKEN_KEY = 'staff_token'
const STAFF_USER_KEY = 'staff_user'
const STAFF_LOGIN_PAGE = '/pages/warehouse/index'

export const staff = {
  get token() {
    return uni.getStorageSync(STAFF_TOKEN_KEY)
  },
  get user() {
    return uni.getStorageSync(STAFF_USER_KEY) || null
  },
  async login(phone, password) {
    const data = await raw('POST', '/api/admin/login', { phone, password })
    uni.setStorageSync(STAFF_TOKEN_KEY, data.token)
    uni.setStorageSync(STAFF_USER_KEY, data.user)
    return data.user
  },
  logout() {
    uni.removeStorageSync(STAFF_TOKEN_KEY)
    uni.removeStorageSync(STAFF_USER_KEY)
  },
}

/** 仓管员请求：未登录或登录过期时回到仓库登录页 */
export async function staffRequest(method, url, data, options = {}) {
  try {
    if (!staff.token) throw { status: 401, message: '请先登录仓库账号' }
    return await raw(method, url, data, staff.token)
  } catch (e) {
    if (e.status === 401) {
      staff.logout()
      // 登录后回到当前页（例如微信直接扫库存码进来，还没登录）
      const page = getCurrentPages().slice(-1)[0]
      if (page && `/${page.route}` !== STAFF_LOGIN_PAGE) {
        const qs = Object.entries(page.options || {}).map(([k, v]) => `${k}=${v}`).join('&')
        const next = encodeURIComponent(`/${page.route}${qs ? `?${qs}` : ''}`)
        uni.redirectTo({ url: `${STAFF_LOGIN_PAGE}?next=${next}` })
      }
    }
    if (!options.silent) uni.showToast({ title: e.message || '请求失败', icon: 'none' })
    throw e
  }
}

export const staffGet = (url, data, options) => staffRequest('GET', url, data, options)
export const staffPost = (url, data, options) => staffRequest('POST', url, data, options)
