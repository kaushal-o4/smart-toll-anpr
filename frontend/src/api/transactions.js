// Toll transaction endpoints: list, receipt JSON/PDF, settle pending, email receipt.
import { api } from './client'
import { useApiMutation, useGet, usePaginatedQuery } from './helpers'

export const useTransactions = (params, options) => usePaginatedQuery('transactions', '/transactions', params, options)
export const useReceipt = (id) => useGet(['transactions', 'receipt', id], `/transactions/${id}/receipt`, null, { enabled: !!id })

export const fetchReceiptPdf = (id) => api.get(`/transactions/${id}/receipt.pdf`, { responseType: 'blob' }).then((r) => r.data)

export const useSettleTransaction = () =>
  useApiMutation(({ id, payment_method }) => api.post(`/transactions/${id}/settle`, { payment_method }), {
    invalidate: ['transactions', 'dashboard'],
    success: 'Transaction settled',
  })
export const useEmailReceipt = () =>
  useApiMutation((id) => api.post(`/transactions/${id}/email-receipt`).then((r) => r.data), {
    success: (d) => d?.message || 'Receipt emailed',
  })
