// Select dropdown on Radix. `SimpleSelect` is a convenience wrapper taking an options array.
// Radix does not allow empty-string values, so "ALL" is used as the "no filter" sentinel.
import * as SP from '@radix-ui/react-select'
import { Check, ChevronDown } from 'lucide-react'
import { cn } from '@/lib/utils'

export const Select = SP.Root
export const SelectValue = SP.Value

export function SelectTrigger({ className, children, ...props }) {
  return (
    <SP.Trigger
      className={cn(
        'flex h-9 w-full items-center justify-between gap-2 whitespace-nowrap rounded-md border border-input bg-background/50 px-3 py-2 text-sm shadow-sm focus:outline-none focus:ring-2 focus:ring-ring disabled:cursor-not-allowed disabled:opacity-50 [&>span]:truncate',
        className,
      )}
      {...props}
    >
      {children}
      <SP.Icon asChild>
        <ChevronDown className="h-4 w-4 opacity-50" />
      </SP.Icon>
    </SP.Trigger>
  )
}

export function SelectContent({ className, children, position = 'popper', ...props }) {
  return (
    <SP.Portal>
      <SP.Content
        position={position}
        className={cn(
          'relative z-50 max-h-72 min-w-[8rem] overflow-hidden rounded-md border bg-popover text-popover-foreground shadow-xl data-[state=open]:animate-in data-[state=open]:fade-in-0',
          position === 'popper' && 'w-full min-w-[var(--radix-select-trigger-width)] data-[side=bottom]:translate-y-1',
          className,
        )}
        {...props}
      >
        <SP.Viewport className="p-1">{children}</SP.Viewport>
      </SP.Content>
    </SP.Portal>
  )
}

export function SelectItem({ className, children, ...props }) {
  return (
    <SP.Item
      className={cn(
        'relative flex w-full cursor-pointer select-none items-center rounded-sm py-1.5 pl-2 pr-8 text-sm outline-none focus:bg-accent focus:text-accent-foreground data-[disabled]:pointer-events-none data-[disabled]:opacity-50',
        className,
      )}
      {...props}
    >
      <span className="absolute right-2 flex h-3.5 w-3.5 items-center justify-center">
        <SP.ItemIndicator>
          <Check className="h-4 w-4" />
        </SP.ItemIndicator>
      </span>
      <SP.ItemText>{children}</SP.ItemText>
    </SP.Item>
  )
}

/** options: array of strings or {value,label}. */
export function SimpleSelect({ value, onChange, options, placeholder, allLabel, className, id, disabled }) {
  const opts = options.map((o) => (typeof o === 'string' ? { value: o, label: o.replace(/_/g, ' ') } : o))
  return (
    <Select value={value || (allLabel ? 'ALL' : undefined)} onValueChange={onChange} disabled={disabled}>
      <SelectTrigger className={className} id={id}>
        <SelectValue placeholder={placeholder} />
      </SelectTrigger>
      <SelectContent>
        {allLabel && <SelectItem value="ALL">{allLabel}</SelectItem>}
        {opts.map((o) => (
          <SelectItem key={o.value} value={String(o.value)}>
            {o.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}
