// Card wrapper for charts: title/description/actions header plus loading, error and empty handling.
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { EmptyState, ErrorState } from './States'
import { cn } from '@/lib/utils'

export function ChartCard({ title, description, actions, loading, error, onRetry, empty, height = 280, className, children }) {
  return (
    <Card className={cn('flex flex-col', className)}>
      <CardHeader className="flex-row items-start justify-between gap-3 space-y-0">
        <div className="space-y-1">
          <CardTitle>{title}</CardTitle>
          {description && <CardDescription>{description}</CardDescription>}
        </div>
        {actions}
      </CardHeader>
      <CardContent className="flex-1">
        <div style={{ height }} className="w-full">
          {loading ? (
            <Skeleton className="h-full w-full" />
          ) : error ? (
            <ErrorState error={error} onRetry={onRetry} compact />
          ) : empty ? (
            <EmptyState title="No data yet" description="Data will appear once vehicles pass the plaza." compact />
          ) : (
            children
          )}
        </div>
      </CardContent>
    </Card>
  )
}

/** Shared Recharts tooltip styling that follows the theme. */
export const chartTooltip = {
  contentStyle: {
    background: 'hsl(var(--popover))',
    border: '1px solid hsl(var(--border))',
    borderRadius: 8,
    fontSize: 12,
    color: 'hsl(var(--popover-foreground))',
  },
  labelStyle: { color: 'hsl(var(--muted-foreground))', marginBottom: 4 },
  itemStyle: { color: 'hsl(var(--popover-foreground))' },
  cursor: { fill: 'hsl(var(--muted) / 0.5)' },
}
export const axisProps = {
  stroke: 'hsl(var(--muted-foreground))',
  fontSize: 11,
  tickLine: false,
  axisLine: false,
}
export const gridProps = { stroke: 'hsl(var(--border))', strokeDasharray: '3 3', vertical: false }
