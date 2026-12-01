import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from './router'

const TOKEN_KEY = 'mxw_admin_token'
const USER_KEY = 'mxw_admin_user'

export const auth = {
  get token() {
    return localStorage.getItem(TOKEN_KEY) || ''
  },
  get user() {
    try {
      return JSON.parse(localStorage.getItem(USER_KEY) || 'null')
    } catch (e) {
      return null
    }
  },
  save({ token, user }) {
    localStorage.setItem(TOKEN_KEY, token)
    localStorage.setItem(USER_KEY, JSON.stringify(user))
  },
  clear() {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(USER_KEY)
  },
}

const http = axios.create({ baseURL: '/api', timeout: 20000 })

http.interceptors.request.use((config) => {
  if (auth.token) config.headers.Authorization = `Bearer ${auth.token}`
  return config
})

http.interceptors.response.use(
  (res) => res.data,
  (err) => {
    const status = err.response?.status
    const detail = err.response?.data?.detail
    let msg = typeof detail === 'string' ? detail : Array.isArray(detail) ? '请检查填写内容' : '网络错误，请稍后重试'
    if (status === 401) {
      auth.clear()
      if (router.currentRoute.value.name !== 'login') {
        router.replace({ name: 'login', query: { redirect: router.currentRoute.value.fullPath } })
      }
      msg = '登录已过期，请重新登录'
    }
    if (!err.config?.silent) ElMessage.error(msg)
    return Promise.reject(err)
  },
)

export const get = (url, params, config) => http.get(url, { params, ...config })
export const post = (url, data, config) => http.post(url, data, config)
export const put = (url, data, config) => http.put(url, data, config)
export const del = (url, config) => http.delete(url, config)

export async function uploadImage(file, folder = 'product') {
  const form = new FormData()
  form.append('file', file)
  const res = await http.post(`/upload?folder=${folder}`, form)
  return res.url
}

/** 需要在新窗口打开的链接（打印、导出），通过 query 携带令牌 */
export function openWithToken(path, params = {}) {
  const qs = new URLSearchParams({ ...params, token: auth.token })
  window.open(`/api${path}?${qs}`, '_blank')
}
