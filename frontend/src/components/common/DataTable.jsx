// Reusable server-side DataTable used by every list page.
// Features: search box, filter slot, clickable sortable headers (sort_by/sort_order), skeleton rows while
// loading, empty + error states, and the Pagination bar. Data must be the contract's paginated shape.
import { ArrowDown, ArrowUp, ArrowUpDown, Search, X } from 'lucide-react'
import { Card } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { Pagination } from '@/components/ui/pagination'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { EmptyState, ErrorState } from './States'
import { cn } from '@/lib/utils'

/**
 * columns: [{ key, header, sortable?, cell?: (row) => node, className?, headClassName? }]
 * table: object returned by useTableState()
 * query: react-query result ({ data, isLoading, isFetching, error, refetch })
 */
export function DataTable({ columns, table, query, searchPlaceholder = 'Search…', toolbar, emptyTitle, emptyDescription, emptyIcon, onRowClick, rowClassName, hideSearch }) {
  const { data, isLoading, error, refetch, isFetching } = query
  const rows = data?.items ?? []

  const sortIcon = (key) => {
    if (table?.sort.by !== key) return <ArrowUpDown className="h-3 w-3 opacity-40" />
    return table.sort.order === 'asc' ? <ArrowUp className="h-3 w-3 text-primary" /> : <ArrowDown className="h-3 w-3 text-primary" />
  }

  return (
    <Card className="overflow-hidden">
      {(!hideSearch || toolbar) && (
        <div className="flex flex-col gap-2 border-b p-3 lg:flex-row lg:items-center">
          {!hideSearch && table && (
            <div className="relative w-full lg:max-w-xs">
              <Search className="absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input value={table.search} onChange={(e) => table.setSearch(e.target.value)} placeholder={searchPlaceholder} className="pl-8 pr-8" aria-label="Search" />
              {table.search && (
                <button className="absolute right-2 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground" onClick={() => table.setSearch('')} aria-label="Clear search">
                  <X className="h-4 w-4" />
                </button>
              )}
            </div>
          )}
          {toolbar && <div className="flex flex-1 flex-wrap items-center gap-2 lg:justify-end">{toolbar}</div>}
        </div>
      )}

      <div className={cn('transition-opacity', isFetching && !isLoading && 'opacity-70')}>
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              {columns.map((c) => (
                <TableHead key={c.key} className={c.headClassName}>
                  {c.sortable && table ? (
                    <button className="inline-flex items-center gap-1 uppercase hover:text-foreground" onClick={() => table.toggleSort(c.sortKey || c.key)}>
                      {c.header} {sortIcon(c.sortKey || c.key)}
                    </button>
                  ) : (
                    c.header
                  )}
                </TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {isLoading ? (
              Array.from({ length: Math.min(table?.pageSize ?? 8, 8) }).map((_, i) => (
                <TableRow key={i}>
                  {columns.map((c) => (
                    <TableCell key={c.key}>
                      <Skeleton className="h-4 w-full max-w-[140px]" />
                    </TableCell>
                  ))}
                </TableRow>
              ))
            ) : error ? (
              <TableRow className="hover:bg-transparent">
                <TableCell colSpan={columns.length}>
                  <ErrorState error={error} onRetry={refetch} />
                </TableCell>
              </TableRow>
            ) : rows.length === 0 ? (
              <TableRow className="hover:bg-transparent">
                <TableCell colSpan={columns.length}>
                  <EmptyState icon={emptyIcon} title={emptyTitle || 'No records found'} description={emptyDescription || 'Try changing the search or filters.'} />
                </TableCell>
              </TableRow>
            ) : (
              rows.map((row, i) => (
                <TableRow
                  key={row.id ?? i}
                  onClick={onRowClick ? () => onRowClick(row) : undefined}
                  className={cn(onRowClick && 'cursor-pointer', rowClassName?.(row))}
                >
                  {columns.map((c) => (
                    <TableCell key={c.key} className={c.className}>
                      {c.cell ? c.cell(row) : (row[c.key] ?? '—')}
                    </TableCell>
                  ))}
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>

      {table && data && !error && (
        <div className="border-t px-3">
          <Pagination
            page={data.page ?? table.page}
            pages={data.pages ?? 1}
            total={data.total ?? rows.length}
            pageSize={table.pageSize}
            onPageChange={table.setPage}
            onPageSizeChange={table.setPageSize}
          />
        </div>
      )}
    </Card>
  )
}

/** Compact labelled filter wrapper for toolbars. */
export function FilterItem({ label, children, className }) {
  return (
    <div className={cn('flex items-center gap-1.5', className)}>
      {label && <span className="hidden text-xs text-muted-foreground xl:inline">{label}</span>}
      {children}
    </div>
  )
}
