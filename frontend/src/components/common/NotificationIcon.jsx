// Round icon chip for a notification type (INFO / WARNING / ALERT / SUCCESS).
import { AlertOctagon, AlertTriangle, CheckCircle2, Info } from 'lucide-react'
import { cn } from '@/lib/utils'

const MAP = {
  ALERT: [AlertOctagon, 'bg-destructive/10 text-destructive'],
  WARNING: [AlertTriangle, 'bg-warning/10 text-warning'],
  SUCCESS: [CheckCircle2, 'bg-success/10 text-success'],
  INFO: [Info, 'bg-info/10 text-info'],
}

export function NotificationIcon({ type, severity, className }) {
  const key = MAP[type] ? type : severity === 'HIGH' ? 'ALERT' : 'INFO'
  const [Icon, tone] = MAP[key]
  return (
    <div className={cn('flex h-8 w-8 shrink-0 items-center justify-center rounded-full', tone, className)}>
      <Icon className="h-4 w-4" />
    </div>
  )
}
