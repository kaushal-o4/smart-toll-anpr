// Dashboard endpoints (/dashboard/*). All auto-refresh every 10 s for the live control-room view.
import { useGet } from './helpers'

const live = { refetchInterval: 10000 }

export const useDashboardStats = () => useGet(['dashboard', 'stats'], '/dashboard/stats', null, live)
export const useRevenueChart = (days) => useGet(['dashboard', 'revenue', days], '/dashboard/revenue-chart', { days }, live)
export const useHourlyTraffic = () => useGet(['dashboard', 'hourly'], '/dashboard/hourly-traffic', null, live)
export const useVehicleDistribution = () => useGet(['dashboard', 'distribution'], '/dashboard/vehicle-distribution', null, live)
export const useRecentTransactions = (limit = 8) => useGet(['dashboard', 'recent', limit], '/dashboard/recent-transactions', { limit }, live)
export const useAlerts = (limit = 6) => useGet(['dashboard', 'alerts', limit], '/dashboard/alerts', { limit }, live)
