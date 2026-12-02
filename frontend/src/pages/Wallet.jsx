// Wallet & FASTag balances: summary tiles, table with low-balance highlighting, recharge modal
// (amount, target FASTAG/WALLET, method) and a history drawer of wallet transactions.
import { useState } from 'react'
import { AlertTriangle, History, IndianRupee, MoreHorizontal, PlusCircle, Wallet as WalletIcon } from 'lucide-react'
import { useRecharge, useWalletHistory, useWallets } from '@/api/wallets'
import { useTableState } from '@/hooks/useTableState'
import { PageHeader } from '@/components/common/PageHeader'
import { DataTable } from '@/components/common/DataTable'
import { PlateTag, StatusBadge } from '@/components/common/StatusBadge'
import { EmptyState } from '@/components/common/States'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { FormField, Label } from '@/components/ui/label'
import { SimpleSelect } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Pagination } from '@/components/ui/pagination'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import { formatDateTime, formatINR } from '@/lib/format'
import { cn } from '@/lib/utils'

const LOW = 200 // ₹ threshold for the low-balance warning
const vid = (w) => w?.vehicle_id ?? w?.id

function RechargeDialog({ wallet, onOpenChange }) {
  const [amount, setAmount] = useState('500')
  const [target, setTarget] = useState('FASTAG')
  const [method, setMethod] = useState('UPI')
  const [error, setError] = useState('')
  const recharge = useRecharge({ onSuccess: () => onOpenChange(false) })
  const submit = (e) => {
    e.preventDefault()
    const n = Number(amount)
    if (!(n >= 10 && n <= 100000)) return setError('Enter an amount between ₹10 and ₹1,00,000')
    setError('')
    recharge.mutate({ vehicleId: vid(wallet), amount: n, target, method })
  }
  return (
    <Dialog open={!!wallet} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>Recharge balance</DialogTitle>
          <DialogDescription>
            {wallet?.vehicle_number} · {wallet?.owner_name}
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="space-y-4">
          <FormField label="Amount (₹)" htmlFor="amt" error={error}>
            <Input id="amt" type="number" min="10" value={amount} invalid={!!error} onChange={(e) => setAmount(e.target.value)} className="font-mono text-lg" />
          </FormField>
          <div className="flex flex-wrap gap-2">
            {[200, 500, 1000, 2000].map((v) => (
              <Button key={v} type="button" size="sm" variant={Number(amount) === v ? 'secondary' : 'outline'} onClick={() => setAmount(String(v))}>
                {formatINR(v, true)}
              </Button>
            ))}
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-1.5">
              <Label>Credit to</Label>
              <SimpleSelect value={target} onChange={setTarget} options={[{ value: 'FASTAG', label: 'FASTag' }, { value: 'WALLET', label: 'Wallet' }]} />
            </div>
            <div className="space-y-1.5">
              <Label>Payment method</Label>
              <SimpleSelect value={method} onChange={setMethod} options={['UPI', 'CARD', 'CASH']} />
            </div>
          </div>
          <div className="rounded-md border bg-muted/30 p-3 text-xs text-muted-foreground">
            Current {target === 'FASTAG' ? 'FASTag' : 'wallet'} balance:{' '}
            <b className="font-mono text-foreground">{formatINR(target === 'FASTAG' ? wallet?.fastag_balance : wallet?.wallet_balance)}</b>
            {Number(amount) > 0 && (
              <>
                {' '}→ <b className="font-mono text-success">{formatINR(Number(target === 'FASTAG' ? wallet?.fastag_balance : wallet?.wallet_balance) + Number(amount))}</b>
              </>
            )}
          </div>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="success" loading={recharge.isPending}>
              Recharge {Number(amount) > 0 && formatINR(amount)}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function HistoryDrawer({ wallet, onOpenChange }) {
  const [page, setPage] = useState(1)
  const q = useWalletHistory(vid(wallet), { page, page_size: 15 })
  const items = q.data?.items || []
  return (
    <Sheet open={!!wallet} onOpenChange={(o) => { if (!o) setPage(1); onOpenChange(o) }}>
      <SheetContent>
        <SheetHeader>
          <SheetTitle>Wallet history</SheetTitle>
          <SheetDescription>
            {wallet?.vehicle_number} · {wallet?.owner_name}
          </SheetDescription>
        </SheetHeader>
        {q.isLoading ? (
          <div className="space-y-2">
            {[0, 1, 2, 3, 4].map((i) => (
              <Skeleton key={i} className="h-14" />
            ))}
          </div>
        ) : !items.length ? (
          <EmptyState icon={History} title="No wallet activity" />
        ) : (
          <>
            <ul className="divide-y rounded-md border">
              {items.map((t) => (
                <li key={t.id} className="flex items-center justify-between gap-3 p-3">
                  <div className="min-w-0">
                    <StatusBadge value={t.type} dot={false} />
                    <p className="mt-1 truncate text-xs text-muted-foreground">{t.reference || '—'}</p>
                    <p className="text-[11px] text-muted-foreground">{formatDateTime(t.created_at)}</p>
                  </div>
                  <div className="text-right font-mono">
                    <p className={cn('font-semibold', t.type === 'DEBIT' ? 'text-destructive' : 'text-success')}>
                      {t.type === 'DEBIT' ? '−' : '+'}
                      {formatINR(t.amount)}
                    </p>
                    <p className="text-[11px] text-muted-foreground">bal {formatINR(t.balance_after)}</p>
                  </div>
                </li>
              ))}
            </ul>
            <Pagination page={page} pages={q.data?.pages} total={q.data?.total ?? 0} pageSize={15} onPageChange={setPage} />
          </>
        )}
      </SheetContent>
    </Sheet>
  )
}

export default function Wallet() {
  const table = useTableState({ sortBy: 'updated_at' })
  const query = useWallets(table.params)
  const [recharging, setRecharging] = useState(null)
  const [history, setHistory] = useState(null)
  const items = query.data?.items || []
  const lowCount = items.filter((w) => Number(w.fastag_balance) < LOW && Number(w.wallet_balance) < LOW).length

  const bal = (v) => <span className={cn('font-mono', Number(v) < LOW ? 'font-semibold text-destructive' : '')}>{formatINR(v)}</span>
  const columns = [
    { key: 'vehicle_number', header: 'Plate', sortable: true, cell: (w) => <PlateTag value={w.vehicle_number} /> },
    { key: 'owner_name', header: 'Owner', sortable: true, cell: (w) => <span className="font-medium">{w.owner_name}</span> },
    { key: 'fastag_balance', header: 'FASTag', sortable: true, cell: (w) => bal(w.fastag_balance) },
    { key: 'wallet_balance', header: 'Wallet', sortable: true, cell: (w) => bal(w.wallet_balance) },
    {
      key: 'total',
      header: 'Total available',
      cell: (w) => <span className="font-mono font-semibold">{formatINR(Number(w.fastag_balance || 0) + Number(w.wallet_balance || 0))}</span>,
    },
    {
      key: 'health',
      header: 'Status',
      cell: (w) =>
        Number(w.fastag_balance) < LOW && Number(w.wallet_balance) < LOW ? (
          <Badge variant="destructive">
            <AlertTriangle className="h-3 w-3" /> Low balance
          </Badge>
        ) : (
          <Badge variant="success">OK</Badge>
        ),
    },
    { key: 'updated_at', header: 'Updated', sortable: true, cell: (w) => <span className="text-xs text-muted-foreground">{formatDateTime(w.updated_at)}</span> },
    {
      key: 'actions',
      header: '',
      className: 'text-right',
      cell: (w) => (
        <div className="flex justify-end gap-1" onClick={(e) => e.stopPropagation()}>
          <Button size="sm" variant="outline" onClick={() => setRecharging(w)}>
            <PlusCircle /> Recharge
          </Button>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" size="icon-sm" aria-label="More">
                <MoreHorizontal />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent>
              <DropdownMenuItem onSelect={() => setHistory(w)}>
                <History /> View history
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      ),
    },
  ]

  return (
    <div>
      <PageHeader
        icon={WalletIcon}
        title="Wallet & FASTag"
        description={`Prepaid balances used for barrier-free deduction · balances below ${formatINR(LOW, true)} are flagged`}
        actions={
          lowCount > 0 && (
            <Badge variant="destructive" className="py-1.5 text-xs">
              <AlertTriangle className="h-3.5 w-3.5" /> {lowCount} low on this page
            </Badge>
          )
        }
      />
      <DataTable
        columns={columns}
        table={table}
        query={query}
        searchPlaceholder="Search plate or owner…"
        emptyIcon={IndianRupee}
        onRowClick={setHistory}
        rowClassName={(w) => (Number(w.fastag_balance) < LOW && Number(w.wallet_balance) < LOW ? 'bg-destructive/[0.05]' : '')}
      />
      <RechargeDialog wallet={recharging} onOpenChange={(o) => !o && setRecharging(null)} />
      <HistoryDrawer wallet={history} onOpenChange={(o) => !o && setHistory(null)} />
    </div>
  )
}
