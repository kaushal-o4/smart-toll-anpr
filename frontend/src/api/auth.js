// Auth endpoints (/auth/*): login, refresh, forgot/reset password, me, logout.
import { api } from './client'

export const authApi = {
  login: (body) => api.post('/auth/login', body).then((r) => r.data),
  me: () => api.get('/auth/me').then((r) => r.data),
  logout: () => api.post('/auth/logout').then((r) => r.data),
  forgotPassword: (email) => api.post('/auth/forgot-password', { email }).then((r) => r.data),
  resetPassword: (token, new_password) => api.post('/auth/reset-password', { token, new_password }).then((r) => r.data),
}
