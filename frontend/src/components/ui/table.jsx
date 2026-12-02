// Semantic table primitives (Table, TableHeader, TableBody, TableRow, TableHead, TableCell) with scroll wrapper.
import { cn } from '@/lib/utils'

export const Table = ({ className, ...p }) => (
  <div className="relative w-full overflow-x-auto scrollbar-thin">
    <table className={cn('w-full caption-bottom text-sm', className)} {...p} />
  </div>
)
export const TableHeader = ({ className, ...p }) => <thead className={cn('[&_tr]:border-b bg-muted/40', className)} {...p} />
export const TableBody = ({ className, ...p }) => <tbody className={cn('[&_tr:last-child]:border-0', className)} {...p} />
export const TableRow = ({ className, ...p }) => (
  <tr className={cn('border-b transition-colors hover:bg-muted/40 data-[state=selected]:bg-muted', className)} {...p} />
)
export const TableHead = ({ className, ...p }) => (
  <th className={cn('h-10 whitespace-nowrap px-3 text-left align-middle text-[11px] font-semibold uppercase tracking-wider text-muted-foreground', className)} {...p} />
)
export const TableCell = ({ className, ...p }) => <td className={cn('whitespace-nowrap px-3 py-2.5 align-middle', className)} {...p} />
