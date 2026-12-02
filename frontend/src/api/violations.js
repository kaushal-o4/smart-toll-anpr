// Violation (e-challan) endpoints: list, manual fine, pay, waive.
import { api } from './client'
import { useApiMutation, usePaginatedQuery } from './helpers'

export const useViolations = (params) => usePaginatedQuery('violations', '/violations', params)

const inv = ['violations', 'dashboard', 'analytics']

export const useCreateViolation = (opts) =>
  useApiMutation((body) => api.post('/violations', body).then((r) => r.data), { invalidate: inv, success: 'Fine issued', ...opts })
export const usePayViolation = () =>
  useApiMutation(({ id, payment_method }) => api.post(`/violations/${id}/pay`, { payment_method }), { invalidate: inv, success: 'Fine marked as paid' })
export const useWaiveViolation = () =>
  useApiMutation(({ id, reason }) => api.post(`/violations/${id}/waive`, { reason }), { invalidate: inv, success: 'Fine waived' })
