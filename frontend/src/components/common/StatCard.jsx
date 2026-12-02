// KPI tile: label, big value, optional change % (green up / red down) and accent icon. Shows a skeleton while loading.
import { ArrowDownRight, ArrowUpRight } from 'lucide-react'
import { Card } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'

const tones = {
  primary: 'text-primary bg-primary/10 border-primary/25',
  info: 'text-info bg-info/10 border-info/25',
  success: 'text-success bg-success/10 border-success/25',
  destructive: 'text-destructive bg-destructive/10 border-destructive/25',
  warning: 'text-warning bg-warning/10 border-warning/25',
}

const bars = { primary: 'bg-primary', info: 'bg-info', success: 'bg-success', destructive: 'bg-destructive', warning: 'bg-warning' }

export function StatCard({ label, value, icon: Icon, change, sub, tone = 'primary', loading, invertChange }) {
  const hasChange = change !== undefined && change !== null && !Number.isNaN(Number(change))
  const up = Number(change) >= 0
  const good = invertChange ? !up : up
  return (
    <Card className="group relative overflow-hidden p-4 transition-colors hover:border-primary/40">
      <div className={cn('absolute inset-x-0 top-0 h-0.5 opacity-80', bars[tone])} />
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">{label}</p>
          {loading ? (
            <Skeleton className="mt-2 h-7 w-24" />
          ) : (
            <p className="mt-1.5 truncate font-mono text-2xl font-bold tabular-nums tracking-tight">{value}</p>
          )}
          <div className="mt-1.5 flex items-center gap-2 text-xs">
            {hasChange && !loading && (
              <span className={cn('inline-flex items-center font-semibold', good ? 'text-success' : 'text-destructive')}>
                {up ? <ArrowUpRight className="h-3.5 w-3.5" /> : <ArrowDownRight className="h-3.5 w-3.5" />}
                {Math.abs(Number(change)).toFixed(1)}%
              </span>
            )}
            {sub && <span className="truncate text-muted-foreground">{sub}</span>}
          </div>
        </div>
        {Icon && (
          <div className={cn('flex h-9 w-9 shrink-0 items-center justify-center rounded-md border', tones[tone])}>
            <Icon className="h-4 w-4" />
          </div>
        )}
      </div>
    </Card>
  )
}
