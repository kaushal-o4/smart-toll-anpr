// Audit logs (ADMIN only): who did what and when — filter by action, user and date range.
import { RotateCcw, ScrollText } from 'lucide-react'
import { useLogs } from '@/api/system'
import { useUsers } from '@/api/users'
import { useTableState } from '@/hooks/useTableState'
import { PageHeader } from '@/components/common/PageHeader'
import { DataTable } from '@/components/common/DataTable'
import { DateRange } from '@/components/common/DateRange'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { SimpleSelect } from '@/components/ui/select'
import { formatDateTime } from '@/lib/format'

const actionVariant = (a = '') => {
  const s = a.toUpperCase()
  if (/DELETE|BLACKLIST|STOLEN|WAIVE|FAIL/.test(s)) return 'destructive'
  if (/CREATE|LOGIN|RECHARGE|PAY|SETTLE/.test(s)) return 'success'
  if (/UPDATE|EDIT|TOGGLE|SETTING/.test(s)) return 'warning'
  return 'secondary'
}

export default function Logs() {
  const table = useTableState({ filters: { action: '', user_id: '', date_from: '', date_to: '' } })
  const query = useLogs(table.params)
  const users = useUsers({ page: 1, page_size: 100 }).data?.items || []
  const f = table.filters

  const columns = [
    { key: 'created_at', header: 'Timestamp', sortable: true, cell: (l) => <span className="font-mono text-xs">{formatDateTime(l.created_at)}</span> },
    {
      key: 'user',
      header: 'User',
      cell: (l) => <span className="text-sm">{l.user?.full_name || l.user?.username || l.username || (l.user_id ? `#${l.user_id}` : 'System')}</span>,
    },
    { key: 'action', header: 'Action', sortable: true, cell: (l) => <Badge variant={actionVariant(l.action)}>{l.action}</Badge> },
    {
      key: 'entity',
      header: 'Entity',
      sortable: true,
      cell: (l) => (
        <span className="text-xs">
          {l.entity || '—'}
          {l.entity_id != null && <span className="text-muted-foreground"> #{l.entity_id}</span>}
        </span>
      ),
    },
    { key: 'details', header: 'Details', cell: (l) => <span className="block max-w-[420px] truncate text-xs text-muted-foreground" title={typeof l.details === 'string' ? l.details : JSON.stringify(l.details)}>{typeof l.details === 'string' ? l.details : JSON.stringify(l.details ?? '') || '—'}</span> },
    { key: 'ip_address', header: 'IP', cell: (l) => <span className="font-mono text-xs text-muted-foreground">{l.ip_address || '—'}</span> },
  ]

  return (
    <div>
      <PageHeader icon={ScrollText} title="Audit logs" description="Immutable trail of every user and system action" />
      <DataTable
        columns={columns}
        table={table}
        query={query}
        searchPlaceholder="Search details, entity…"
        emptyIcon={ScrollText}
        toolbar={
          <>
            <Input className="h-9 w-[150px] uppercase" placeholder="Action e.g. LOGIN" value={f.action} onChange={(e) => table.setFilter('action', e.target.value.toUpperCase())} aria-label="Filter by action" />
            <SimpleSelect className="w-[160px]" value={f.user_id ? String(f.user_id) : ''} onChange={(v) => table.setFilter('user_id', v)} allLabel="All users" options={users.map((u) => ({ value: String(u.id), label: u.full_name || u.username }))} />
            <DateRange
              from={f.date_from}
              to={f.date_to}
              onChange={({ date_from, date_to }) => {
                table.setFilter('date_from', date_from)
                table.setFilter('date_to', date_to)
              }}
            />
            <Button variant="ghost" size="icon" onClick={table.resetFilters} aria-label="Reset filters" title="Reset filters">
              <RotateCcw />
            </Button>
          </>
        }
      />
    </div>
  )
}
