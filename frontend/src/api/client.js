// Axios instance shared by all API hooks.
// - Attaches the JWT access token to every request.
// - On 401, tries POST /auth/refresh once (shared promise) and replays the request; if that fails, logs out.
// - Token storage: localStorage when "Remember me" was ticked, otherwise sessionStorage.
import axios from 'axios'

export const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1').replace(/\/$/, '')

const KEYS = { access: 'tv-access', refresh: 'tv-refresh', user: 'tv-user', remember: 'tv-remember' }

const store = () => (localStorage.getItem(KEYS.remember) === '1' ? localStorage : sessionStorage)

export const tokenStore = {
  get access() {
    return store().getItem(KEYS.access)
  },
  get refresh() {
    return store().getItem(KEYS.refresh)
  },
  get user() {
    try {
      return JSON.parse(store().getItem(KEYS.user) || 'null')
    } catch {
      return null
    }
  },
  save({ access_token, refresh_token, user }, remember) {
    if (remember !== undefined) {
      this.clear()
      localStorage.setItem(KEYS.remember, remember ? '1' : '0')
    }
    const s = store()
    if (access_token) s.setItem(KEYS.access, access_token)
    if (refresh_token) s.setItem(KEYS.refresh, refresh_token)
    if (user) s.setItem(KEYS.user, JSON.stringify(user))
  },
  clear() {
    ;[localStorage, sessionStorage].forEach((s) => [KEYS.access, KEYS.refresh, KEYS.user].forEach((k) => s.removeItem(k)))
  },
}

export const api = axios.create({ baseURL: API_URL, timeout: 30000 })

api.interceptors.request.use((config) => {
  const t = tokenStore.access
  if (t) config.headers.Authorization = `Bearer ${t}`
  return config
})

let refreshing = null

async function refreshToken() {
  const rt = tokenStore.refresh
  if (!rt) throw new Error('No refresh token')
  const { data } = await axios.post(`${API_URL}/auth/refresh`, { refresh_token: rt })
  tokenStore.save(data)
  return data.access_token
}

api.interceptors.response.use(
  (res) => res,
  async (error) => {
    const original = error.config
    const status = error.response?.status
    const isAuthCall = original?.url?.includes('/auth/login') || original?.url?.includes('/auth/refresh')
    if (status === 401 && original && !original._retry && !isAuthCall) {
      original._retry = true
      try {
        refreshing = refreshing || refreshToken().finally(() => (refreshing = null))
        const token = await refreshing
        original.headers.Authorization = `Bearer ${token}`
        return api(original)
      } catch {
        tokenStore.clear()
        window.dispatchEvent(new Event('tv:logout'))
      }
    }
    return Promise.reject(error)
  },
)

/** Absolute URL for backend media paths such as "/media/plates/x.jpg". */
export function mediaUrl(path) {
  if (!path) return null
  if (/^(https?:|data:|blob:)/.test(path)) return path
  const origin = /^https?:/.test(API_URL) ? new URL(API_URL).origin : window.location.origin
  return origin + (path.startsWith('/') ? path : `/${path}`)
}

/** WebSocket URL derived from the REST base URL. */
export function wsUrl(path) {
  const base = /^https?:/.test(API_URL) ? API_URL : window.location.origin + API_URL
  return base.replace(/^http/, 'ws') + path
}

/** Drop empty filter values so they are not sent as `?status=`. */
export function cleanParams(params = {}) {
  return Object.fromEntries(Object.entries(params).filter(([, v]) => v !== '' && v !== null && v !== undefined && v !== 'ALL'))
}
