// Tabs primitives on Radix (segmented control look). Used for chart range toggles and settings sections.
import * as TP from '@radix-ui/react-tabs'
import { cn } from '@/lib/utils'

export const Tabs = TP.Root
export const TabsList = ({ className, ...p }) => (
  <TP.List className={cn('inline-flex h-9 items-center justify-center rounded-lg bg-muted p-1 text-muted-foreground', className)} {...p} />
)
export const TabsTrigger = ({ className, ...p }) => (
  <TP.Trigger
    className={cn(
      'inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-md px-3 py-1 text-xs font-medium transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-50 data-[state=active]:bg-background data-[state=active]:text-foreground data-[state=active]:shadow [&_svg]:size-3.5',
      className,
    )}
    {...p}
  />
)
export const TabsContent = ({ className, ...p }) => <TP.Content className={cn('mt-4 focus-visible:outline-none', className)} {...p} />
