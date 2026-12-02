// Analytics endpoints: overview aggregates, 7x24 heatmap, and revenue/traffic predictions.
import { useGet } from './helpers'

export const useAnalyticsOverview = (days) => useGet(['analytics', 'overview', days], '/analytics/overview', { days })
export const useHeatmap = (days = 7) => useGet(['analytics', 'heatmap', days], '/analytics/heatmap', { days })
export const usePredictions = (days_ahead = 7) =>
  useGet(['analytics', 'predictions', days_ahead], '/analytics/predictions', { days_ahead })
