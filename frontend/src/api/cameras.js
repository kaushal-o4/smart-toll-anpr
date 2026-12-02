// Camera + detection endpoints: camera list, MJPEG stream/snapshot URLs, live detection feed,
// simulate traffic and upload-an-image ANPR.
import { api, API_URL, tokenStore } from './client'
import { useApiMutation, useGet } from './helpers'

export const useCameras = (options) => useGet(['cameras'], '/cameras', null, { refetchInterval: 15000, ...options })
export const useLiveDetections = (limit = 20) =>
  useGet(['detections', 'live', limit], '/detections/live', { limit }, { refetchInterval: 3000 })

/**
 * <img> tags cannot send an Authorization header, so the JWT is appended as `?token=`.
 * The backend should accept either the header or this query param on stream/snapshot.
 */
export const streamUrl = (id, nonce = '') => `${API_URL}/cameras/${id}/stream?token=${encodeURIComponent(tokenStore.access || '')}${nonce ? `&_=${nonce}` : ''}`
export const snapshotUrl = (id, nonce = Date.now()) => `${API_URL}/cameras/${id}/snapshot?token=${encodeURIComponent(tokenStore.access || '')}&_=${nonce}`

export const fetchSnapshot = (id) => api.get(`/cameras/${id}/snapshot`, { responseType: 'blob' }).then((r) => r.data)

const inv = ['detections', 'dashboard', 'transactions', 'violations', 'notifications', 'cameras']

export const useSimulate = () =>
  useApiMutation((body = { count: 5 }) => api.post('/detections/simulate', body).then((r) => r.data), {
    invalidate: inv,
    success: (_d, v) => `Simulated ${v?.count ?? 5} vehicle pass${(v?.count ?? 5) > 1 ? 'es' : ''}`,
  })

export const useUploadDetection = (opts) =>
  useApiMutation(
    ({ file, camera_code }) => {
      const fd = new FormData()
      fd.append('file', file)
      if (camera_code) fd.append('camera_code', camera_code)
      return api.post('/detections/upload', fd, { headers: { 'Content-Type': 'multipart/form-data' }, timeout: 120000 }).then((r) => r.data)
    },
    { invalidate: inv, ...opts },
  )
