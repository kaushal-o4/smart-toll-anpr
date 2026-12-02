// Generic react-query helpers reused by every domain API file:
// usePaginatedQuery (contract pagination shape), useGet, and useApiMutation (toasts + cache invalidation).
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api, cleanParams } from './client'
import { errorMessage } from '@/lib/utils'

/** GET a paginated list: returns {items,total,page,page_size,pages}. */
export function usePaginatedQuery(key, url, params, options = {}) {
  const p = cleanParams(params)
  return useQuery({
    queryKey: [key, url, p],
    queryFn: async () => (await api.get(url, { params: p })).data,
    placeholderData: keepPreviousData,
    ...options,
  })
}

/** Simple GET query. */
export function useGet(queryKey, url, params, options = {}) {
  return useQuery({
    queryKey: params ? [...queryKey, cleanParams(params)] : queryKey,
    queryFn: async () => (await api.get(url, { params: params ? cleanParams(params) : undefined })).data,
    ...options,
  })
}

/**
 * Mutation with standard UX: success toast, error toast with backend `detail`,
 * and invalidation of the given query-key prefixes.
 */
export function useApiMutation(mutationFn, { invalidate = [], success, onSuccess, silentError } = {}) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: (data, vars) => {
      invalidate.forEach((k) => qc.invalidateQueries({ queryKey: [k] }))
      const msg = typeof success === 'function' ? success(data, vars) : success
      if (msg) toast.success(msg)
      onSuccess?.(data, vars)
    },
    onError: (err) => {
      if (!silentError) toast.error(errorMessage(err))
    },
  })
}
