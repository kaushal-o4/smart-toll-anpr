// Transactions: filterable/sortable toll ledger, receipt modal with QR code, PDF download, email receipt,
// settle pending payments (CASH/UPI) and client-side CSV export of the current page.
import { useState } from 'react'
import { QRCodeSVG } from 'qrcode.react'
import { CheckCircle2, Download, FileDown, Mail, MoreHorizontal, ReceiptIndianRupee, RotateCcw } from 'lucide-react'
import { toast } from 'sonner'
import { fetchReceiptPdf, useEmailReceipt, useReceipt, useSettleTransaction, useTransactions } from '@/api/transactions'
import { useTableState } from '@/hooks/useTableState'
import { PageHeader } from '@/components/common/PageHeader'
import { DataTable, FilterItem } from '@/components/common/DataTable'
import { DateRange } from '@/components/common/DateRange'
import { PlateTag, StatusBadge } from '@/components/common/StatusBadge'
import { Button } from '@/components/ui/button'
import { SimpleSelect } from '@/components/ui/select'
import { Separator } from '@/components/ui/separator'
import { Skeleton } from '@/components/ui/skeleton'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import { PAYMENT_METHODS, TXN_STATUS, VEHICLE_TYPES } from '@/lib/constants'
import { formatDateTime, formatINR } from '@/lib/format'
import { cn, downloadBlob, errorMessage, exportCsv } from '@/lib/utils'

function ReceiptDialog({ txn, onOpenChange }) {
  const receipt = useReceipt(txn?.id)
  const email = useEmailReceipt()
  const [pdfLoading, setPdfLoading] = useState(false)
  const r = { ...txn, ...(receipt.data || {}) }
  const qr = r.qr_code || (txn ? JSON.stringify({ txn: txn.txn_id, plate: txn.vehicle_number, amount: txn.total_amount }) : '')

  const pdf = async () => {
    setPdfLoading(true)
    try {
      downloadBlob(await fetchReceiptPdf(txn.id), `receipt_${txn.txn_id}.pdf`)
    } catch (e) {
      toast.error(errorMessage(e, 'Could not download PDF'))
    } finally {
      setPdfLoading(false)
    }
  }
  const line = (label, value, strong) => (
    <div className={cn('flex justify-between py-1 text-sm', strong && 'text-base font-bold')}>
      <span className={strong ? '' : 'text-muted-foreground'}>{label}</span>
      <span className="font-mono">{value}</span>
    </div>
  )

  return (
    <Dialog open={!!txn} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>Toll receipt</DialogTitle>
          <DialogDescription className="font-mono">{txn?.txn_id}</DialogDescription>
        </DialogHeader>
        {txn && (
          <div className="rounded-lg border bg-muted/20 p-4">
            <div className="flex items-start justify-between gap-4">
              <div className="space-y-1.5">
                <PlateTag value={r.vehicle_number} className="text-sm" />
                <p className="text-sm font-medium">{r.owner_name || 'UNKNOWN'}</p>
                <p className="text-xs text-muted-foreground">{r.vehicle_type_code?.replace('_', ' ')} · {r.camera?.name || r.camera?.code || '—'}</p>
                <p className="text-xs text-muted-foreground">{formatDateTime(r.created_at)}</p>
                <StatusBadge value={r.status} />
              </div>
              <div className="rounded-md bg-white p-2">
                {receipt.isLoading ? <Skeleton className="h-[104px] w-[104px]" /> : <QRCodeSVG value={qr} size={104} level="M" />}
              </div>
            </div>
            <Separator className="my-3" />
            {line('Toll amount', formatINR(r.toll_amount))}
            {line('GST', formatINR(r.tax_amount))}
            {Number(r.fine_amount) > 0 && line('Fine', formatINR(r.fine_amount))}
            <Separator className="my-2" />
            {line('Total', formatINR(r.total_amount), true)}
            <div className="mt-2 grid grid-cols-2 gap-1 text-xs text-muted-foreground">
              <span>Payment: {r.payment_method}</span>
              <span className="text-right">Balance after: {r.balance_after != null ? formatINR(r.balance_after) : '—'}</span>
              {r.speed_kmph != null && <span>Speed: {Math.round(r.speed_kmph)} km/h</span>}
              {r.confidence != null && <span className="text-right">ANPR conf: {Math.round(Number(r.confidence) * (r.confidence <= 1 ? 100 : 1))}%</span>}
            </div>
          </div>
        )}
        <DialogFooter>
          <Button variant="outline" onClick={() => email.mutate(txn.id)} loading={email.isPending}>
            {!email.isPending && <Mail />} Email receipt
          </Button>
          <Button onClick={pdf} loading={pdfLoading}>
            {!pdfLoading && <Download />} Download PDF
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function SettleDialog({ txn, onOpenChange }) {
  const [method, setMethod] = useState('UPI')
  const settle = useSettleTransaction()
  return (
    <Dialog open={!!txn} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-sm">
        <DialogHeader>
          <DialogTitle>Settle pending payment</DialogTitle>
          <DialogDescription>
            Collect {formatINR(txn?.total_amount)} for {txn?.vehicle_number} and mark the transaction as SUCCESS.
          </DialogDescription>
        </DialogHeader>
        <SimpleSelect value={method} onChange={setMethod} options={['UPI', 'CASH']} />
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button variant="success" loading={settle.isPending} onClick={() => settle.mutate({ id: txn.id, payment_method: method }, { onSuccess: () => onOpenChange(false) })}>
            Confirm payment
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

export default function Transactions() {
  const table = useTableState({ filters: { status: '', payment_method: '', vehicle_type: '', date_from: '', date_to: '' } })
  const query = useTransactions(table.params)
  const [receipt, setReceipt] = useState(null)
  const [settling, setSettling] = useState(null)

  const columns = [
    { key: 'txn_id', header: 'Txn ID', sortable: true, cell: (t) => <span className="font-mono text-xs">{t.txn_id}</span> },
    { key: 'created_at', header: 'Date / time', sortable: true, cell: (t) => <span className="text-xs text-muted-foreground">{formatDateTime(t.created_at)}</span> },
    { key: 'vehicle_number', header: 'Plate', sortable: true, cell: (t) => <PlateTag value={t.vehicle_number} /> },
    { key: 'owner_name', header: 'Owner', cell: (t) => <span className="block max-w-[150px] truncate">{t.owner_name || 'UNKNOWN'}</span> },
    { key: 'vehicle_type_code', header: 'Class', cell: (t) => <span className="text-xs">{t.vehicle_type_code?.replace('_', ' ')}</span> },
    { key: 'camera', header: 'Lane', cell: (t) => <span className="text-xs text-muted-foreground">{t.camera?.code || '—'}</span> },
    {
      key: 'speed_kmph',
      header: 'Speed',
      sortable: true,
      cell: (t) => <span className={cn('font-mono text-xs', Number(t.fine_amount) > 0 && 'text-destructive')}>{t.speed_kmph != null ? `${Math.round(t.speed_kmph)} km/h` : '—'}</span>,
    },
    { key: 'payment_method', header: 'Method', cell: (t) => <span className="text-xs font-medium">{t.payment_method}</span> },
    {
      key: 'total_amount',
      header: 'Amount',
      sortable: true,
      cell: (t) => (
        <div className="font-mono">
          <span className="font-semibold">{formatINR(t.total_amount)}</span>
          {Number(t.fine_amount) > 0 && <span className="block text-[10px] text-destructive">incl. fine {formatINR(t.fine_amount)}</span>}
        </div>
      ),
    },
    { key: 'status', header: 'Status', sortable: true, cell: (t) => <StatusBadge value={t.status} /> },
    {
      key: 'actions',
      header: '',
      className: 'text-right',
      cell: (t) => (
        <div onClick={(e) => e.stopPropagation()}>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" size="icon-sm" aria-label="Row actions">
                <MoreHorizontal />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent>
              <DropdownMenuItem onSelect={() => setReceipt(t)}>
                <ReceiptIndianRupee /> View receipt
              </DropdownMenuItem>
              {t.status === 'PENDING' && (
                <DropdownMenuItem onSelect={() => setSettling(t)}>
                  <CheckCircle2 /> Settle payment
                </DropdownMenuItem>
              )}
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      ),
    },
  ]

  const exportPage = () => {
    const rows = query.data?.items || []
    if (!rows.length) return toast.info('Nothing to export')
    exportCsv(
      rows,
      [
        { header: 'Txn ID', value: (t) => t.txn_id },
        { header: 'Date', value: (t) => formatDateTime(t.created_at) },
        { header: 'Plate', value: (t) => t.vehicle_number },
        { header: 'Owner', value: (t) => t.owner_name },
        { header: 'Class', value: (t) => t.vehicle_type_code },
        { header: 'Camera', value: (t) => t.camera?.code },
        { header: 'Speed (km/h)', value: (t) => t.speed_kmph },
        { header: 'Toll', value: (t) => t.toll_amount },
        { header: 'GST', value: (t) => t.tax_amount },
        { header: 'Fine', value: (t) => t.fine_amount },
        { header: 'Total', value: (t) => t.total_amount },
        { header: 'Method', value: (t) => t.payment_method },
        { header: 'Status', value: (t) => t.status },
      ],
      `transactions_page${table.page}_${new Date().toISOString().slice(0, 10)}.csv`,
    )
  }

  const f = table.filters
  return (
    <div>
      <PageHeader
        icon={ReceiptIndianRupee}
        title="Transactions"
        description="Every toll deduction with GST, fines and payment status"
        actions={
          <Button variant="outline" onClick={exportPage}>
            <FileDown /> Export CSV
          </Button>
        }
      />
      <DataTable
        columns={columns}
        table={table}
        query={query}
        searchPlaceholder="Search txn ID, plate, owner…"
        emptyIcon={ReceiptIndianRupee}
        onRowClick={setReceipt}
        toolbar={
          <>
            <SimpleSelect className="w-[130px]" value={f.status} onChange={(v) => table.setFilter('status', v)} allLabel="All status" options={TXN_STATUS} />
            <SimpleSelect className="w-[130px]" value={f.payment_method} onChange={(v) => table.setFilter('payment_method', v)} allLabel="All methods" options={PAYMENT_METHODS} />
            <SimpleSelect className="w-[140px]" value={f.vehicle_type} onChange={(v) => table.setFilter('vehicle_type', v)} allLabel="All classes" options={VEHICLE_TYPES} />
            <FilterItem>
              <DateRange
                from={f.date_from}
                to={f.date_to}
                onChange={({ date_from, date_to }) => {
                  table.setFilter('date_from', date_from)
                  table.setFilter('date_to', date_to)
                }}
              />
            </FilterItem>
            <Button variant="ghost" size="icon" onClick={table.resetFilters} aria-label="Reset filters" title="Reset filters">
              <RotateCcw />
            </Button>
          </>
        }
      />
      <ReceiptDialog txn={receipt} onOpenChange={(o) => !o && setReceipt(null)} />
      <SettleDialog txn={settling} onOpenChange={(o) => !o && setSettling(null)} />
    </div>
  )
}
