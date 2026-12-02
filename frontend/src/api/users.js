// User management endpoints (admin only): list, create/update/delete, toggle active, permission matrix.
import { api } from './client'
import { useApiMutation, useGet, usePaginatedQuery } from './helpers'

export const useUsers = (params) => usePaginatedQuery('users', '/users', params)
export const usePermissions = () => useGet(['users', 'permissions'], '/users/permissions', null, { staleTime: Infinity })

export const useSaveUser = (opts) =>
  useApiMutation(({ id, ...body }) => (id ? api.put(`/users/${id}`, body) : api.post('/users', body)).then((r) => r.data), {
    invalidate: ['users'],
    success: (_d, v) => (v.id ? 'User updated' : 'User created'),
    ...opts,
  })
export const useDeleteUser = () => useApiMutation((id) => api.delete(`/users/${id}`), { invalidate: ['users'], success: 'User deleted' })
export const useToggleUser = () =>
  useApiMutation((id) => api.post(`/users/${id}/toggle-active`), { invalidate: ['users'], success: 'User status updated' })
