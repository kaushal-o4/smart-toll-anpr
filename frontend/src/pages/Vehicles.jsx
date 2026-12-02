// Vehicles registry: searchable/sortable/filterable table, create/edit modal with plate validation,
// delete confirm, blacklist/stolen toggles (admin), and a details drawer with balances + recent passes.
// Supports ?search=PLATE from the global top-bar search.
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Ban, Car, Eye, MoreHorizontal, Pencil, Plus, ShieldAlert, Trash2 } from 'lucide-react'
import { useBlacklistVehicle, useDeleteVehicle, useSaveVehicle, useStolenVehicle, useVehicleTypes, useVehicles } from '@/api/vehicles'
import { useTransactions } from '@/api/transactions'
import { useAuth } from '@/context/AuthContext'
import { useTableState } from '@/hooks/useTableState'
import { PageHeader } from '@/components/common/PageHeader'
import { DataTable, FilterItem } from '@/components/common/DataTable'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { PlateTag, StatusBadge } from '@/components/common/StatusBadge'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { FormField } from '@/components/ui/label'
import { SimpleSelect } from '@/components/ui/select'
import { Switch } from '@/components/ui/switch'
import { Separator } from '@/components/ui/separator'
import { Skeleton } from '@/components/ui/skeleton'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import { isValidPlate, normalizePlate, VEHICLE_TYPES } from '@/lib/constants'
import { formatDate, formatDateTime, formatINR } from '@/lib/format'
import { cn } from '@/lib/utils'

const EMPTY = {
  vehicle_number: '',
  owner_name: '',
  owner_phone: '',
  owner_email: '',
  vehicle_type_id: '',
  model: '',
  manufacturer: '',
  color: '',
  rc_number: '',
  fastag_id: '',
  fastag_balance: '0',
  insurance_number: '',
  insurance_expiry: '',
  registration_date: '',
}

function validate(f) {
  const e = {}
  if (!isValidPlate(f.vehicle_number)) e.vehicle_number = 'Invalid Indian plate (e.g. MH12AB1234 or 22BH1234AA)'
  if (!f.owner_name.trim()) e.owner_name = 'Owner name is required'
  if (f.owner_phone && !/^(\+91)?[6-9]\d{9}$/.test(f.owner_phone.replace(/\s/g, ''))) e.owner_phone = 'Enter a valid 10-digit Indian mobile'
  if (f.owner_email && !/^\S+@\S+\.\S+$/.test(f.owner_email)) e.owner_email = 'Invalid email'
  if (!f.vehicle_type_id) e.vehicle_type_id = 'Select a vehicle type'
  if (f.fastag_balance !== '' && (Number.isNaN(Number(f.fastag_balance)) || Number(f.fastag_balance) < 0)) e.fastag_balance = 'Must be ≥ 0'
  return e
}

function VehicleFormDialog({ open, onOpenChange, vehicle, types }) {
  const [form, setForm] = useState(EMPTY)
  const [errors, setErrors] = useState({})
  const save = useSaveVehicle({ onSuccess: () => onOpenChange(false) })

  useEffect(() => {
    if (!open) return
    setErrors({})
    setForm(
      vehicle
        ? Object.fromEntries(Object.keys(EMPTY).map((k) => [k, k === 'vehicle_type_id' ? String(vehicle.vehicle_type?.id ?? '') : k.endsWith('_date') || k.endsWith('_expiry') ? String(vehicle[k] ?? '').slice(0, 10) : String(vehicle[k] ?? '')]))
        : EMPTY,
    )
  }, [open, vehicle])

  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e?.target ? e.target.value : e }))
  const submit = (e) => {
    e.preventDefault()
    const errs = validate(form)
    setErrors(errs)
    if (Object.keys(errs).length) return
    const body = Object.fromEntries(Object.entries(form).map(([k, v]) => [k, v === '' ? null : v]))
    body.vehicle_number = normalizePlate(form.vehicle_number)
    body.vehicle_type_id = Number(form.vehicle_type_id)
    body.fastag_balance = Number(form.fastag_balance || 0)
    save.mutate(vehicle ? { id: vehicle.id, ...body } : body)
  }

  const field = (k, label, props = {}) => (
    <FormField label={label} htmlFor={k} error={errors[k]}>
      <Input id={k} value={form[k]} onChange={set(k)} invalid={!!errors[k]} {...props} />
    </FormField>
  )

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>{vehicle ? 'Edit vehicle' : 'Register vehicle'}</DialogTitle>
          <DialogDescription>Plate is normalised (uppercase, no spaces/hyphens) before saving.</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2" noValidate>
          {field('vehicle_number', 'Vehicle number *', { className: 'font-mono uppercase', placeholder: 'MH12AB1234' })}
          <FormField label="Vehicle type *" error={errors.vehicle_type_id}>
            <SimpleSelect value={form.vehicle_type_id} onChange={set('vehicle_type_id')} placeholder="Select type" options={types.map((t) => ({ value: String(t.id), label: `${t.name} · ${formatINR(t.toll_amount)}` }))} />
          </FormField>
          {field('owner_name', 'Owner name *')}
          {field('owner_phone', 'Owner phone', { placeholder: '9876543210' })}
          {field('owner_email', 'Owner email', { type: 'email' })}
          {field('manufacturer', 'Manufacturer', { placeholder: 'Maruti Suzuki' })}
          {field('model', 'Model', { placeholder: 'Swift' })}
          {field('color', 'Color')}
          {field('rc_number', 'RC number')}
          {field('fastag_id', 'FASTag ID')}
          {field('fastag_balance', 'FASTag balance (₹)', { type: 'number', min: 0, step: '0.01' })}
          {field('insurance_number', 'Insurance number')}
          {field('insurance_expiry', 'Insurance expiry', { type: 'date' })}
          {field('registration_date', 'Registration date', { type: 'date' })}
          <DialogFooter className="sm:col-span-2">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={save.isPending}>
              {vehicle ? 'Save changes' : 'Register vehicle'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function VehicleDrawer({ vehicle, onOpenChange }) {
  const txns = useTransactions({ search: vehicle?.vehicle_number, page: 1, page_size: 6, sort_by: 'created_at', sort_order: 'desc' }, { enabled: !!vehicle })
  const v = vehicle
  const row = (label, value) => (
    <div className="flex justify-between gap-4 py-1.5 text-sm">
      <span className="text-muted-foreground">{label}</span>
      <span className="text-right font-medium">{value || '—'}</span>
    </div>
  )
  return (
    <Sheet open={!!v} onOpenChange={onOpenChange}>
      <SheetContent>
        {v && (
          <>
            <SheetHeader>
              <SheetTitle className="flex items-center gap-3">
                <PlateTag value={v.vehicle_number} className="text-sm" />
              </SheetTitle>
              <SheetDescription>
                {[v.manufacturer, v.model, v.color].filter(Boolean).join(' · ') || 'Vehicle details'} · {v.vehicle_type?.name}
              </SheetDescription>
            </SheetHeader>
            <div className="flex flex-wrap gap-2">
              {v.is_blacklisted && <Badge variant="destructive">Blacklisted</Badge>}
              {v.is_stolen && <Badge variant="destructive">Stolen</Badge>}
              {!v.is_blacklisted && !v.is_stolen && <Badge variant="success">Clear</Badge>}
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-lg border bg-muted/30 p-3">
                <p className="text-[10px] uppercase tracking-wider text-muted-foreground">FASTag balance</p>
                <p className={cn('mt-1 font-mono text-xl font-bold', Number(v.fastag_balance) < 100 && 'text-destructive')}>{formatINR(v.fastag_balance)}</p>
              </div>
              <div className="rounded-lg border bg-muted/30 p-3">
                <p className="text-[10px] uppercase tracking-wider text-muted-foreground">Wallet balance</p>
                <p className={cn('mt-1 font-mono text-xl font-bold', Number(v.wallet_balance) < 100 && 'text-destructive')}>{formatINR(v.wallet_balance)}</p>
              </div>
            </div>
            <div>
              <h4 className="mb-1 text-xs font-semibold uppercase tracking-wider text-muted-foreground">Owner</h4>
              {row('Name', v.owner_name)}
              {row('Phone', v.owner_phone)}
              {row('Email', v.owner_email)}
              <Separator className="my-2" />
              <h4 className="mb-1 text-xs font-semibold uppercase tracking-wider text-muted-foreground">Registration</h4>
              {row('Toll tariff', formatINR(v.vehicle_type?.toll_amount))}
              {row('RC number', v.rc_number)}
              {row('FASTag ID', v.fastag_id)}
              {row('Insurance', v.insurance_number)}
              {row('Insurance expiry', formatDate(v.insurance_expiry))}
              {row('Registered on', formatDate(v.registration_date))}
            </div>
            <div>
              <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">Recent transactions</h4>
              {txns.isLoading ? (
                <Skeleton className="h-24 w-full" />
              ) : !txns.data?.items?.length ? (
                <p className="text-sm text-muted-foreground">No passes recorded.</p>
              ) : (
                <ul className="divide-y rounded-md border">
                  {txns.data.items.map((t) => (
                    <li key={t.id} className="flex items-center justify-between gap-2 p-2.5 text-sm">
                      <div>
                        <p className="font-mono text-xs">{t.txn_id}</p>
                        <p className="text-xs text-muted-foreground">{formatDateTime(t.created_at)}</p>
                      </div>
                      <div className="text-right">
                        <p className="font-mono font-semibold">{formatINR(t.total_amount)}</p>
                        <StatusBadge value={t.status} dot={false} />
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </>
        )}
      </SheetContent>
    </Sheet>
  )
}

export default function Vehicles() {
  const { isAdmin } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()
  const table = useTableState({ sortBy: 'created_at', search: searchParams.get('search') || '', filters: { vehicle_type: '', is_blacklisted: '', is_stolen: '' } })
  const query = useVehicles(table.params)
  const types = useVehicleTypes().data || []
  const [editing, setEditing] = useState(null) // null | {} (new) | vehicle
  const [viewing, setViewing] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const del = useDeleteVehicle()
  const blacklist = useBlacklistVehicle()
  const stolen = useStolenVehicle()
  const { setSearch } = table

  // React to new ?search= values from the global search bar.
  const urlSearch = searchParams.get('search')
  useEffect(() => {
    if (urlSearch !== null) {
      setSearch(urlSearch)
      setSearchParams({}, { replace: true })
    }
  }, [urlSearch, setSearch, setSearchParams])

  const columns = [
    { key: 'vehicle_number', header: 'Plate', sortable: true, cell: (v) => <PlateTag value={v.vehicle_number} /> },
    {
      key: 'owner_name',
      header: 'Owner',
      sortable: true,
      cell: (v) => (
        <div className="max-w-[180px]">
          <p className="truncate font-medium">{v.owner_name}</p>
          <p className="truncate text-xs text-muted-foreground">{v.owner_phone}</p>
        </div>
      ),
    },
    { key: 'vehicle_type', header: 'Type', cell: (v) => <Badge variant="secondary">{v.vehicle_type?.name || v.vehicle_type?.code}</Badge> },
    { key: 'model', header: 'Model', cell: (v) => <span className="text-muted-foreground">{[v.manufacturer, v.model].filter(Boolean).join(' ') || '—'}</span> },
    { key: 'fastag_balance', header: 'FASTag', sortable: true, cell: (v) => <span className={cn('font-mono', Number(v.fastag_balance) < 100 && 'font-semibold text-destructive')}>{formatINR(v.fastag_balance)}</span> },
    { key: 'wallet_balance', header: 'Wallet', cell: (v) => <span className="font-mono">{formatINR(v.wallet_balance)}</span> },
    {
      key: 'flags',
      header: 'Flags',
      cell: (v) => (
        <div className="flex items-center gap-3" onClick={(e) => e.stopPropagation()}>
          <label className="flex items-center gap-1.5 text-xs" title="Blacklisted">
            <Switch variant="destructive" checked={!!v.is_blacklisted} disabled={!isAdmin} onCheckedChange={(c) => blacklist.mutate({ id: v.id, is_blacklisted: c, reason: c ? 'Flagged from dashboard' : 'Cleared from dashboard' })} />
            <Ban className={cn('h-3.5 w-3.5', v.is_blacklisted ? 'text-destructive' : 'text-muted-foreground')} />
          </label>
          <label className="flex items-center gap-1.5 text-xs" title="Stolen">
            <Switch variant="destructive" checked={!!v.is_stolen} disabled={!isAdmin} onCheckedChange={(c) => stolen.mutate({ id: v.id, is_stolen: c })} />
            <ShieldAlert className={cn('h-3.5 w-3.5', v.is_stolen ? 'text-destructive' : 'text-muted-foreground')} />
          </label>
        </div>
      ),
    },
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
              <DropdownMenuItem onSelect={() => setViewing(v)}>
                <Eye /> View details
              </DropdownMenuItem>
              {isAdmin && (
                <>
                  <DropdownMenuItem onSelect={() => setEditing(v)}>
                    <Pencil /> Edit
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem destructive onSelect={() => setDeleting(v)}>
                    <Trash2 /> Delete
                  </DropdownMenuItem>
                </>
              )}
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      ),
    },
  ]

  const boolOpts = [
    { value: 'true', label: 'Yes' },
    { value: 'false', label: 'No' },
  ]

  return (
    <div>
      <PageHeader
        icon={Car}
        title="Vehicle registry"
        description="Registered vehicles, FASTag details and watch-list flags"
        actions={
          isAdmin && (
            <Button onClick={() => setEditing({})}>
              <Plus /> Register vehicle
            </Button>
          )
        }
      />
      <DataTable
        columns={columns}
        table={table}
        query={query}
        searchPlaceholder="Search plate, owner, phone…"
        emptyIcon={Car}
        onRowClick={setViewing}
        rowClassName={(v) => (v.is_blacklisted || v.is_stolen ? 'bg-destructive/[0.04]' : '')}
        toolbar={
          <>
            <FilterItem label="Type">
              <SimpleSelect className="w-[150px]" value={table.filters.vehicle_type} onChange={(v) => table.setFilter('vehicle_type', v)} allLabel="All types" options={VEHICLE_TYPES} />
            </FilterItem>
            <FilterItem label="Blacklisted">
              <SimpleSelect className="w-[130px]" value={table.filters.is_blacklisted} onChange={(v) => table.setFilter('is_blacklisted', v)} allLabel="Blacklist: any" options={boolOpts} />
            </FilterItem>
            <FilterItem label="Stolen">
              <SimpleSelect className="w-[120px]" value={table.filters.is_stolen} onChange={(v) => table.setFilter('is_stolen', v)} allLabel="Stolen: any" options={boolOpts} />
            </FilterItem>
          </>
        }
      />

      <VehicleFormDialog open={!!editing} onOpenChange={(o) => !o && setEditing(null)} vehicle={editing?.id ? editing : null} types={types} />
      <VehicleDrawer vehicle={viewing} onOpenChange={(o) => !o && setViewing(null)} />
      <ConfirmDialog
        open={!!deleting}
        onOpenChange={(o) => !o && setDeleting(null)}
        destructive
        title="Delete vehicle?"
        description={`This permanently removes ${deleting?.vehicle_number} from the registry. Past transactions are kept.`}
        confirmLabel="Delete"
        loading={del.isPending}
        onConfirm={async () => {
          await del.mutateAsync(deleting.id).catch(() => {})
          setDeleting(null)
        }}
      />
    </div>
  )
}
