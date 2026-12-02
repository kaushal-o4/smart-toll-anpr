// User avatar on Radix Avatar with initials fallback.
import * as AV from '@radix-ui/react-avatar'
import { cn } from '@/lib/utils'

export function Avatar({ name = '', src, className }) {
  const initials =
    name
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((s) => s[0]?.toUpperCase())
      .join('') || '?'
  return (
    <AV.Root className={cn('relative flex h-8 w-8 shrink-0 overflow-hidden rounded-full', className)}>
      {src && <AV.Image src={src} alt={name} className="aspect-square h-full w-full" />}
      <AV.Fallback className="flex h-full w-full items-center justify-center bg-primary/15 text-xs font-semibold text-primary">{initials}</AV.Fallback>
    </AV.Root>
  )
}
