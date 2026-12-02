// Tooltip on Radix. `Tip` is a shorthand: <Tip label="...">child</Tip>. TooltipProvider is mounted once in App.
import * as TT from '@radix-ui/react-tooltip'
import { cn } from '@/lib/utils'

export const TooltipProvider = TT.Provider
export const Tooltip = TT.Root
export const TooltipTrigger = TT.Trigger

export function TooltipContent({ className, sideOffset = 6, ...props }) {
  return (
    <TT.Portal>
      <TT.Content
        sideOffset={sideOffset}
        className={cn('z-50 rounded-md border bg-popover px-2.5 py-1 text-xs text-popover-foreground shadow-md animate-in fade-in-0 zoom-in-95', className)}
        {...props}
      />
    </TT.Portal>
  )
}

export function Tip({ label, side = 'top', children }) {
  if (!label) return children
  return (
    <Tooltip>
      <TooltipTrigger asChild>{children}</TooltipTrigger>
      <TooltipContent side={side}>{label}</TooltipContent>
    </Tooltip>
  )
}
