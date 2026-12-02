// Empty and error placeholders used by tables, charts and lists.
import { AlertTriangle, Inbox, RefreshCw } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { errorMessage } from '@/lib/utils'
import { cn } from '@/lib/utils'

export function EmptyState({ icon: Icon = Inbox, title = 'Nothing here', description, action, compact }) {
  return (
    <div className={cn('flex h-full flex-col items-center justify-center text-center', compact ? 'gap-1 py-6' : 'gap-2 py-12')}>
      <div className="flex h-11 w-11 items-center justify-center rounded-full border border-dashed bg-muted/50 text-muted-foreground">
        <Icon className="h-5 w-5" />
      </div>
      <p className="mt-1 text-sm font-medium">{title}</p>
      {description && <p className="max-w-xs text-xs text-muted-foreground">{description}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  )
}

export function ErrorState({ error, onRetry, compact }) {
  return (
    <div className={cn('flex h-full flex-col items-center justify-center gap-2 text-center', compact ? 'py-6' : 'py-12')}>
      <div className="flex h-11 w-11 items-center justify-center rounded-full bg-destructive/10 text-destructive">
        <AlertTriangle className="h-5 w-5" />
      </div>
      <p className="text-sm font-medium">Couldn't load data</p>
      <p className="max-w-sm text-xs text-muted-foreground">{errorMessage(error)}</p>
      {onRetry && (
        <Button size="sm" variant="outline" onClick={onRetry} className="mt-1">
          <RefreshCw /> Retry
        </Button>
      )}
    </div>
  )
}
