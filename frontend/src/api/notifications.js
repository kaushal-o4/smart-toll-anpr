// Notification endpoints: paginated list, unread count, mark one / all as read.
import { api } from './client'
import { useApiMutation, useGet, usePaginatedQuery } from './helpers'

export const useNotifications = (params, options) => usePaginatedQuery('notifications', '/notifications', params, options)
export const useUnreadCount = () =>
  useGet(['notifications', 'unread-count'], '/notifications/unread-count', null, { refetchInterval: 30000 })

export const useMarkRead = () => useApiMutation((id) => api.post(`/notifications/${id}/read`), { invalidate: ['notifications'] })
export const useMarkAllRead = () =>
  useApiMutation(() => api.post('/notifications/read-all'), { invalidate: ['notifications'], success: 'All notifications marked as read' })
