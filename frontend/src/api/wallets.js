// Wallet / FASTag balance endpoints: list balances, wallet history, recharge.
import { api } from './client'
import { useApiMutation, usePaginatedQuery } from './helpers'

export const useWallets = (params) => usePaginatedQuery('wallets', '/wallets', params)
export const useWalletHistory = (vehicleId, params) =>
  usePaginatedQuery('wallet-history', `/wallets/${vehicleId}/history`, params,{ enabled: !!vehicleId })

export const useRecharge = (opts) =>
  useApiMutation(({ vehicleId, ...body }) => api.post(`/wallets/${vehicleId}/recharge`, body).then((r) => r.data), {
    invalidate: ['wallets', 'wallet-history', 'vehicles'],
    success: 'Recharge successful',
    ...opts,
  })
