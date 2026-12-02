// System endpoints: audit logs (admin), settings key/value store, health check.
import { api } from './client'
import { useApiMutation, useGet, usePaginatedQuery } from './helpers'

export const useLogs = (params) => usePaginatedQuery('logs', '/logs', params)
export const useSettings = () => useGet(['settings'], '/settings', null, { staleTime: 30000 })
export const useHealth = () => useGet(['health'], '/health', null, { refetchInterval: 30000, retry: 0 })

export const useSaveSettings = () =>
  useApiMutation((body) => api.put('/settings', body).then((r) => r.data), { invalidate: ['settings'], success: 'Settings saved' })
