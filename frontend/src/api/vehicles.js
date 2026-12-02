// Vehicle registry endpoints (/vehicles, /vehicle-types): list, CRUD, blacklist/stolen flags, tariffs.
import { api } from './client'
import { useApiMutation, useGet, usePaginatedQuery } from './helpers'

export const useVehicles = (params) => usePaginatedQuery('vehicles', '/vehicles', params)
export const useVehicle = (id) => useGet(['vehicles', 'one', id], `/vehicles/${id}`, null, { enabled: !!id })
export const useVehicleTypes = () => useGet(['vehicle-types'], '/vehicle-types', null, { staleTime: 60000 })

const inv = ['vehicles', 'wallets', 'dashboard']

export const useSaveVehicle = (opts) =>
  useApiMutation(({ id, ...body }) => (id ? api.put(`/vehicles/${id}`, body) : api.post('/vehicles', body)).then((r) => r.data), {
    invalidate: inv,
    success: (_d, v) => (v.id ? 'Vehicle updated' : 'Vehicle registered'),
    ...opts,
  })
export const useDeleteVehicle = () =>
  useApiMutation((id) => api.delete(`/vehicles/${id}`), { invalidate: inv, success: 'Vehicle deleted' })
export const useBlacklistVehicle = () =>
  useApiMutation(({ id, is_blacklisted, reason }) => api.post(`/vehicles/${id}/blacklist`, { is_blacklisted, reason }), {
    invalidate: inv,
    success: (_d, v) => (v.is_blacklisted ? 'Vehicle blacklisted' : 'Removed from blacklist'),
  })
export const useStolenVehicle = () =>
  useApiMutation(({ id, is_stolen }) => api.post(`/vehicles/${id}/stolen`, { is_stolen }), {
    invalidate: inv,
    success: (_d, v) => (v.is_stolen ? 'Marked as stolen' : 'Stolen flag cleared'),
  })
export const useUpdateTariff = () =>
  useApiMutation(({ id, toll_amount }) => api.put(`/vehicle-types/${id}`, { toll_amount }), {
    invalidate: ['vehicle-types'],
    success: 'Tariff updated',
  })
