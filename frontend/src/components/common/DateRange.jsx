// Two native date inputs (from / to) used as a compact date-range filter in table toolbars.
import { Input } from '@/components/ui/input'

export function DateRange({ from, to, onChange }) {
  return (
    <div className="flex items-center gap-1">
      <Input type="date" value={from || ''} max={to || undefined} onChange={(e) => onChange({ date_from: e.target.value, date_to: to })} className="h-9 w-[140px]" aria-label="From date" />
      <span className="text-xs text-muted-foreground">to</span>
      <Input type="date" value={to || ''} min={from || undefined} onChange={(e) => onChange({ date_from: from, date_to: e.target.value })} className="h-9 w-[140px]" aria-label="To date" />
    </div>
  )
}
