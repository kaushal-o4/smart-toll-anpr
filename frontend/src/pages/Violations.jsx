// Violations (e-challans): filterable table with severity badges, evidence viewer, pay / waive (admin)
// actions and a modal to issue a manual fine.
import { useState } from 'react'
import { CheckCircle2, Eye, Gavel, MoreHorizontal, Plus, RotateCcw, ShieldAlert, XCircle } from 'lucide-react'
import { useCreateViolation, usePayViolation, useViolations, useWaiveViolation } from '@/api/violations'
import { useAuth } from '@/context/AuthContext'
import { useTableState } from '@/hooks/useTableState'
import { PageHeader } from '@/components/common/PageHeader'
import { DataTable } from '@/components/common/DataTable'
import { DateRange } from '@/components/common/DateRange'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { EvidenceImage } from '@/components/common/EvidenceImage'
import { PlateTag, StatusBadge } from '@/components/common/StatusBadge'
import { Button } from '@/components/ui/button'
import { Input, Textarea } from '@/components/ui/input'
import { FormField } from '@/components/ui/label'
import { SimpleSelect } from '@/components/ui/select'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import { FINE_STATUS, isValidPlate, normalizePlate, SEVERITY, VIOLATION_TYPES } from '@/lib/constants'
import { formatDateTime, formatINR, titleCase } from '@/lib/format'
import { cn } from '@/lib/utils'

function ManualFineDialog({ open, onOpenChange }) {
  const empty = { vehicle_number: '', description: '', fine_amount: '500', severity: 'MEDIUM' }
  const [form, setForm] = useState(empty)
  const [errors, setErrors] = useState({})
  const create = useCreateViolation({
    onSuccess: () => {
      onOpenChange(false)
      setForm(empty)
    },
  })
  const submit = (e) => {
    e.preventDefault()
    const errs = {}
    if (!isValidPlate(form.vehicle_number)) errs.vehicle_number = 'Invalid Indian plate number'
    if (!form.description.trim()) errs.description = 'Describe the offence'
    if (!(Number(form.fine_amount) > 0)) errs.fine_amount = 'Fine must be greater than 0'
    setErrors(errs)
    if (Object.keys(errs).length) return
    create.mutate({ ...form, type: 'MANUAL', vehicle_number: normalizePlate(form.vehicle_number), fine_amount: Number(form.fine_amount) })
  }
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Issue manual fine</DialogTitle>
          <DialogDescription>Creates a MANUAL violation and notifies the owner by SMS (mock).</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="space-y-4" noValidate>
          <div className="grid gap-4 sm:grid-cols-2">
            <FormField label="Vehicle number *" htmlFor="vn" error={errors.vehicle_number}>
              <Input id="vn" className="font-mono uppercase" value={form.vehicle_number} invalid={!!errors.vehicle_number} onChange={(e) => setForm({ ...form, vehicle_number: e.target.value })} placeholder="KA01AB1234" />
            </FormField>
            <FormField label="Fine amount (₹) *" htmlFor="fa" error={errors.fine_amount}>
              <Input id="fa" type="number" min="1" value={form.fine_amount} invalid={!!errors.fine_amount} onChange={(e) => setForm({ ...form, fine_amount: e.target.value })} />
            </FormField>
          </div>
          <FormField label="Severity">
            <SimpleSelect value={form.severity} onChange={(v) => setForm({ ...form, severity: v })} options={SEVERITY} />
          </FormField>
          <FormField label="Description *" htmlFor="desc" error={errors.description}>
            <Textarea id="desc" value={form.description} invalid={!!errors.description} onChange={(e) => setForm({ ...form, description: e.target.value })} placeholder="e.g. Lane violation / no FASTag / obstructing traffic" />
          </FormField>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={create.isPending}>
              Issue fine
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function EvidenceDialog({ v, onOpenChange }) {
  return (
    <Dialog open={!!v} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        {v && (
          <>
            <DialogHeader>
              <DialogTitle className="flex items-center gap-3">
                Violation evidence <span className="font-mono text-sm text-muted-foreground">{v.violation_id}</span>
              </DialogTitle>
              <DialogDescription>{v.description}</DialogDescription>
            </DialogHeader>
            <EvidenceImage src={v.evidence_image_url} className="aspect-video w-full" />
            <div className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
              {[
                ['Plate', <PlateTag key="p" value={v.vehicle_number} />],
                ['Type', <StatusBadge key="t" value={v.type} />],
                ['Severity', <StatusBadge key="s" value={v.severity} />],
                ['Status', <StatusBadge key="st" value={v.status} />],
                ['Speed', v.speed_kmph != null ? `${Math.round(v.speed_kmph)} / ${v.speed_limit ?? '—'} km/h` : '—'],
                ['Fine', formatINR(v.fine_amount)],
                ['Camera', v.camera?.name || v.camera?.code || '—'],
                ['Detected', formatDateTime(v.created_at)],
              ].map(([k, val]) => (
                <div key={k}>
                  <p className="text-[10px] uppercase tracking-wider text-muted-foreground">{k}</p>
                  <div className="mt-1 font-medium">{val}</div>
                </div>
              ))}
            </div>
          </>
        )}
      </DialogContent>
    </Dialog>
  )
}

export default function Violations() {
  const { isAdmin } = useAuth()
  const table = useTableState({ filters: { type: '', status: '', severity: '', date_from: '', date_to: '' } })
  const query = useViolations(table.params)
  const [manualOpen, setManualOpen] = useState(false)
  const [evidence, setEvidence] = useState(null)
  const [paying, setPaying] = useState(null)
  const [waiving, setWaiving] = useState(null)
  const [payMethod, setPayMethod] = useState('UPI')
  const pay = usePayViolation()
  const waive = useWaiveViolation()

  const columns = [
    { key: 'violation_id', header: 'Challan', sortable: true, cell: (v) => <span className="font-mono text-xs">{v.violation_id}</span> },
    { key: 'created_at', header: 'Date / time', sortable: true, cell: (v) => <span className="text-xs text-muted-foreground">{formatDateTime(v.created_at)}</span> },
    { key: 'evidence', header: 'Evidence', cell: (v) => <EvidenceImage src={v.evidence_image_url} className="h-10 w-16 text-[9px] [&_svg]:h-3 [&_svg]:w-3" /> },
    { key: 'vehicle_number', header: 'Plate', sortable: true, cell: (v) => <PlateTag value={v.vehicle_number} /> },
    { key: 'type', header: 'Type', sortable: true, cell: (v) => <StatusBadge value={v.type} dot={false} /> },
    {
      key: 'speed_kmph',
      header: 'Speed',
      sortable: true,
      cell: (v) =>
        v.speed_kmph != null ? (
          <span className={cn('font-mono text-xs', v.speed_limit && v.speed_kmph > v.speed_limit && 'font-semibold text-destructive')}>
            {Math.round(v.speed_kmph)}
            <span className="text-muted-foreground"> / {v.speed_limit ?? '—'}</span>
          </span>
        ) : (
          <span className="text-muted-foreground">—</span>
        ),
    },
    { key: 'fine_amount', header: 'Fine', sortable: true, cell: (v) => <span className="font-mono font-semibold">{formatINR(v.fine_amount)}</span> },
    { key: 'severity', header: 'Severity', sortable: true, cell: (v) => <StatusBadge value={v.severity} /> },
    { key: 'status', header: 'Status', sortable: true, cell: (v) => <StatusBadge value={v.status} /> },
    {
      key: 'actions',
      header: '',
      className: 'text-right',
      cell: (v) => (
        <div onClick={(e) => e.stopPropagation()}>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" size="icon-sm" aria-label="Row actions">
                <MoreHorizontal />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent>
              <DropdownMenuItem onSelect={() => setEvidence(v)}>
                <Eye /> View evidence
              </DropdownMenuItem>
              {v.status === 'UNPAID' && (
                <>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem onSelect={() => setPaying(v)}>
                    <CheckCircle2 /> Mark as paid
                  </DropdownMenuItem>
                  {isAdmin && (
                    <DropdownMenuItem destructive onSelect={() => setWaiving(v)}>
                      <XCircle /> Waive fine
                    </DropdownMenuItem>
                  )}
                </>
              )}
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      ),
    },
  ]

  const f = table.filters
  return (
    <div>
      <PageHeader
        icon={ShieldAlert}
        title="Violations & e-challans"
        description="Overspeed, duplicate plate, blacklisted/stolen and manual fines"
        actions={
          <Button onClick={() => setManualOpen(true)}>
            <Plus /> Manual fine
          </Button>
        }
      />
      <DataTable
        columns={columns}
        table={table}
        query={query}
        searchPlaceholder="Search challan, plate, owner…"
        emptyIcon={Gavel}
        emptyTitle="No violations found"
        onRowClick={setEvidence}
        rowClassName={(v) => (v.severity === 'HIGH' && v.status === 'UNPAID' ? 'bg-destructive/[0.04]' : '')}
        toolbar={
          <>
            <SimpleSelect className="w-[160px]" value={f.type} onChange={(v) => table.setFilter('type', v)} allLabel="All types" options={VIOLATION_TYPES.map((t) => ({ value: t, label: titleCase(t) }))} />
            <SimpleSelect className="w-[120px]" value={f.status} onChange={(v) => table.setFilter('status', v)} allLabel="All status" options={FINE_STATUS} />
            <SimpleSelect className="w-[130px]" value={f.severity} onChange={(v) => table.setFilter('severity', v)} allLabel="All severity" options={SEVERITY} />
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

      <ManualFineDialog open={manualOpen} onOpenChange={setManualOpen} />
      <EvidenceDialog v={evidence} onOpenChange={(o) => !o && setEvidence(null)} />

      <Dialog open={!!paying} onOpenChange={(o) => !o && setPaying(null)}>
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle>Record fine payment</DialogTitle>
            <DialogDescription>
              {paying?.violation_id} · {paying?.vehicle_number} · {formatINR(paying?.fine_amount)}
            </DialogDescription>
          </DialogHeader>
          <SimpleSelect value={payMethod} onChange={setPayMethod} options={['UPI', 'CASH', 'WALLET', 'FASTAG']} />
          <DialogFooter>
            <Button variant="outline" onClick={() => setPaying(null)}>
              Cancel
            </Button>
            <Button variant="success" loading={pay.isPending} onClick={() => pay.mutate({ id: paying.id, payment_method: payMethod }, { onSuccess: () => setPaying(null) })}>
              Mark paid
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={!!waiving}
        onOpenChange={(o) => !o && setWaiving(null)}
        destructive
        withReason
        title="Waive this fine?"
        description={`${waiving?.violation_id} · ${formatINR(waiving?.fine_amount)} will be marked WAIVED. This is recorded in the audit log.`}
        confirmLabel="Waive fine"
        loading={waive.isPending}
        onConfirm={async (reason) => {
          await waive.mutateAsync({ id: waiving.id, reason }).catch(() => {})
          setWaiving(null)
        }}
      />
    </div>
  )
}
