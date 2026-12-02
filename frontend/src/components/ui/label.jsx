// Accessible form label (Radix Label) + FormField wrapper that shows a validation error under the control.
import * as LabelPrimitive from '@radix-ui/react-label'
import { cn } from '@/lib/utils'

export function Label({ className, ...props }) {
  return <LabelPrimitive.Root className={cn('text-xs font-medium leading-none text-muted-foreground peer-disabled:opacity-70', className)} {...props} />
}

export function FormField({ label, htmlFor, error, hint, className, children }) {
  return (
    <div className={cn('space-y-1.5', className)}>
      {label && <Label htmlFor={htmlFor}>{label}</Label>}
      {children}
      {error ? <p className="text-xs text-destructive">{error}</p> : hint ? <p className="text-xs text-muted-foreground">{hint}</p> : null}
    </div>
  )
}
