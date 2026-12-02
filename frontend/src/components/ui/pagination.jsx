// Pagination bar: "Showing x–y of N", page-size selector and numbered page buttons with ellipsis.
import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight } from 'lucide-react'
import { Button } from './button'
import { SimpleSelect } from './select'
import { formatNumber } from '@/lib/format'

function pageList(page, pages) {
  if (pages <= 7) return Array.from({ length: pages }, (_, i) => i + 1)
  const out = [1]
  const start = Math.max(2, page - 1)
  const end = Math.min(pages - 1, page + 1)
  if (start > 2) out.push('…l')
  for (let i = start; i <= end; i++) out.push(i)
  if (end < pages - 1) out.push('…r')
  out.push(pages)
  return out
}

export function Pagination({ page, pages, total, pageSize, onPageChange, onPageSizeChange }) {
  const from = total === 0 ? 0 : (page - 1) * pageSize + 1
  const to = Math.min(page * pageSize, total)
  const last = Math.max(pages || 1, 1)
  return (
    <div className="flex flex-col items-center justify-between gap-3 px-1 py-3 text-xs text-muted-foreground sm:flex-row">
      <div className="flex items-center gap-3">
        <span>
          Showing <b className="text-foreground">{formatNumber(from)}</b>–<b className="text-foreground">{formatNumber(to)}</b> of{' '}
          <b className="text-foreground">{formatNumber(total)}</b>
        </span>
        {onPageSizeChange && (
          <div className="flex items-center gap-1.5">
            <span className="hidden sm:inline">Rows</span>
            <SimpleSelect className="h-8 w-[70px]" value={String(pageSize)} onChange={(v) => onPageSizeChange(Number(v))} options={['10', '20', '50', '100']} />
          </div>
        )}
      </div>
      <nav className="flex items-center gap-1" aria-label="Pagination">
        <Button variant="outline" size="icon-sm" onClick={() => onPageChange(1)} disabled={page <= 1} aria-label="First page">
          <ChevronsLeft />
        </Button>
        <Button variant="outline" size="icon-sm" onClick={() => onPageChange(page - 1)} disabled={page <= 1} aria-label="Previous page">
          <ChevronLeft />
        </Button>
        {pageList(page, last).map((p) =>
          typeof p === 'string' ? (
            <span key={p} className="px-1">
              …
            </span>
          ) : (
            <Button key={p} variant={p === page ? 'default' : 'ghost'} size="icon-sm" onClick={() => onPageChange(p)} className="hidden sm:inline-flex">
              {p}
            </Button>
          ),
        )}
        <span className="px-2 sm:hidden">
          {page} / {last}
        </span>
        <Button variant="outline" size="icon-sm" onClick={() => onPageChange(page + 1)} disabled={page >= last} aria-label="Next page">
          <ChevronRight />
        </Button>
        <Button variant="outline" size="icon-sm" onClick={() => onPageChange(last)} disabled={page >= last} aria-label="Last page">
          <ChevronsRight />
        </Button>
      </nav>
    </div>
  )
}
