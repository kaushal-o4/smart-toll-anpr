// Report endpoints: history list, generate (PDF/EXCEL/CSV), download file as blob.
import { api } from './client'
import { useApiMutation, usePaginatedQuery } from './helpers'

export const useReports = (params) => usePaginatedQuery('reports', '/reports', params)

export const useGenerateReport = (opts) =>
  useApiMutation((body) => api.post('/reports/generate', body).then((r) => r.data), {
    invalidate: ['reports'],
    success: 'Report generated',
    ...opts,
  })

/** Download a report; filename comes from Content-Disposition when present. */
export async function downloadReport(id, fallbackName) {
  const res = await api.get(`/reports/${id}/download`, { responseType: 'blob' })
  const cd = res.headers['content-disposition'] || ''
  const m = cd.match(/filename\*?=(?:UTF-8'')?"?([^";]+)"?/i)
  return { blob: res.data, filename: m ? decodeURIComponent(m[1]) : fallbackName }
}
