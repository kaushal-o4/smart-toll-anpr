// TollVision brand mark (gantry + plate glyph) with optional wordmark.
import { cn } from '@/lib/utils'

export function Logo({ collapsed, className }) {
  return (
    <div className={cn('flex items-center gap-2.5', className)}>
      <svg viewBox="0 0 32 32" className="h-8 w-8 shrink-0" aria-hidden>
        <rect width="32" height="32" rx="7" className="fill-primary/15" />
        <path d="M6 23h20M9 23V12l7-4 7 4v11" className="stroke-primary" strokeWidth="2.4" fill="none" strokeLinejoin="round" />
        <rect x="12.5" y="15" width="7" height="3.2" rx="1" className="fill-info" />
      </svg>
      {!collapsed && (
        <div className="leading-tight">
          <div className="text-[15px] font-bold tracking-tight">
            Toll<span className="text-primary">Vision</span>
          </div>
          <div className="text-[10px] font-medium uppercase tracking-[0.18em] opacity-60">ANPR Control</div>
        </div>
      )}
    </div>
  )
}
