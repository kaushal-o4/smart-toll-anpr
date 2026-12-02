// Maps every contract enum value (transaction status, fine status, severity, camera status, role…) to a colored Badge.
// Also exports PlateTag, the Indian number-plate styled label.
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'

const MAP = {
  SUCCESS: 'success',
  PAID: 'success',
  ONLINE: 'success',
  ACTIVE: 'success',
  RECHARGE: 'success',
  REFUND: 'info',
  PENDING: 'warning',
  UNPAID: 'warning',
  MAINTENANCE: 'warning',
  MEDIUM: 'warning',
  WARNING: 'warning',
  FAILED: 'destructive',
  OFFLINE: 'destructive',
  HIGH: 'destructive',
  ALERT: 'destructive',
  DEBIT: 'destructive',
  INACTIVE: 'muted',
  WAIVED: 'muted',
  LOW: 'info',
  INFO: 'info',
  ADMIN: 'default',
  OPERATOR: 'info',
  OVERSPEED: 'destructive',
  BLACKLISTED: 'destructive',
  STOLEN: 'destructive',
  DUPLICATE_PLATE: 'warning',
  MANUAL: 'secondary',
}

export function StatusBadge({ value, className, dot = true }) {
  if (!value) return <span className="text-muted-foreground">—</span>
  const v = String(value).toUpperCase()
  const variant = MAP[v] || 'secondary'
  return (
    <Badge variant={variant} className={className}>
      {dot && <span className="h-1.5 w-1.5 rounded-full bg-current" />}
      {v.replace(/_/g, ' ')}
    </Badge>
  )
}

export function PlateTag({ value, className }) {
  return <span className={cn('plate', className)}>{value || 'UNKNOWN'}</span>
}
