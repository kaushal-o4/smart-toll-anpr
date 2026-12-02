// Settings: plaza/enforcement parameters (PUT /settings), vehicle-type tariffs (PUT /vehicle-types/{id}),
// profile info and appearance (theme). Editing is ADMIN-only; operators see read-only values.
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Building2, IndianRupee, Moon, Palette, Save, Settings as SettingsIcon, Sun, User } from 'lucide-react'
import { useSaveSettings, useSettings } from '@/api/system'
import { useUpdateTariff, useVehicleTypes } from '@/api/vehicles'
import { useAuth } from '@/context/AuthContext'
import { useTheme } from '@/context/ThemeContext'
import { PageHeader } from '@/components/common/PageHeader'
import { ErrorState } from '@/components/common/States'
import { StatusBadge } from '@/components/common/StatusBadge'
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { FormField } from '@/components/ui/label'
import { Avatar } from '@/components/ui/avatar'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { formatDateTime, formatINR } from '@/lib/format'
import { cn } from '@/lib/utils'

const FIELDS = [
  { key: 'PLAZA_NAME', label: 'Plaza name', type: 'text', hint: 'Printed on receipts and reports' },
  { key: 'SPEED_LIMIT_KMPH', label: 'Speed limit (km/h)', type: 'number', min: 5, max: 200, hint: 'Vehicles above this are fined' },
  { key: 'GST_PERCENT', label: 'GST on toll (%)', type: 'number', min: 0, max: 50, hint: 'Default 18%' },
  { key: 'OVERSPEED_BASE_FINE', label: 'Overspeed base fine (₹)', type: 'number', min: 0, hint: 'Default ₹500' },
  { key: 'OVERSPEED_PER_KMPH', label: 'Fine per km/h above limit (₹)', type: 'number', min: 0, hint: 'Default ₹100 (capped at ₹5000)' },
]

function GeneralSettings({ isAdmin }) {
  const q = useSettings()
  const save = useSaveSettings()
  const [form, setForm] = useState({})
  const [errors, setErrors] = useState({})
  useEffect(() => {
    if (q.data) setForm(Object.fromEntries(FIELDS.map((f) => [f.key, q.data[f.key] ?? ''])))
  }, [q.data])

  const submit = (e) => {
    e.preventDefault()
    const errs = {}
    FIELDS.forEach((f) => {
      const v = form[f.key]
      if (f.type === 'text' && !String(v).trim()) errs[f.key] = 'Required'
      if (f.type === 'number' && (v === '' || Number.isNaN(Number(v)) || Number(v) < (f.min ?? -Infinity) || Number(v) > (f.max ?? Infinity)))
        errs[f.key] = `Enter a value${f.min != null ? ` ≥ ${f.min}` : ''}${f.max != null ? ` and ≤ ${f.max}` : ''}`
    })
    setErrors(errs)
    if (Object.keys(errs).length) return
    save.mutate(Object.fromEntries(Object.entries(form).map(([k, v]) => [k, String(v)])))
  }

  // Live preview of the overspeed fine formula from the contract.
  const limit = Number(form.SPEED_LIMIT_KMPH) || 30
  const fine = (speed) => Math.min(5000, Number(form.OVERSPEED_BASE_FINE || 0) + Number(form.OVERSPEED_PER_KMPH || 0) * (speed - limit))

  if (q.error) return <ErrorState error={q.error} onRetry={q.refetch} />
  return (
    <Card>
      <form onSubmit={submit}>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Building2 className="h-4 w-4 text-primary" /> Plaza & enforcement
          </CardTitle>
          <CardDescription>{isAdmin ? 'Changes apply to new detections immediately.' : 'Read-only — only administrators can change these values.'}</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          {q.isLoading
            ? FIELDS.map((f) => <Skeleton key={f.key} className="h-14" />)
            : FIELDS.map((f) => (
                <FormField key={f.key} label={f.label} htmlFor={f.key} error={errors[f.key]} hint={f.hint} className={f.type === 'text' ? 'sm:col-span-2' : ''}>
                  <Input
                    id={f.key}
                    type={f.type}
                    min={f.min}
                    max={f.max}
                    step="any"
                    disabled={!isAdmin}
                    value={form[f.key] ?? ''}
                    invalid={!!errors[f.key]}
                    onChange={(e) => setForm({ ...form, [f.key]: e.target.value })}
                  />
                </FormField>
              ))}
          {!q.isLoading && (
            <div className="rounded-md border border-dashed bg-muted/20 p-3 text-xs sm:col-span-2">
              <p className="mb-2 font-semibold uppercase tracking-wider text-muted-foreground">Fine preview</p>
              <div className="flex flex-wrap gap-4 font-mono">
                {[limit + 5, limit + 15, limit + 30].map((s) => (
                  <span key={s}>
                    {s} km/h → <b className="text-destructive">{formatINR(fine(s))}</b>
                  </span>
                ))}
              </div>
            </div>
          )}
        </CardContent>
        {isAdmin && (
          <CardFooter className="justify-end">
            <Button type="submit" loading={save.isPending}>
              {!save.isPending && <Save />} Save settings
            </Button>
          </CardFooter>
        )}
      </form>
    </Card>
  )
}

function TariffRow({ t, isAdmin }) {
  const [amount, setAmount] = useState(String(t.toll_amount ?? 0))
  const update = useUpdateTariff()
  useEffect(() => setAmount(String(t.toll_amount ?? 0)), [t.toll_amount])
  const dirty = Number(amount) !== Number(t.toll_amount)
  const invalid = amount === '' || Number(amount) < 0 || Number.isNaN(Number(amount))
  return (
    <TableRow>
      <TableCell>
        <p className="font-medium">{t.name}</p>
        <p className="font-mono text-xs text-muted-foreground">{t.code}</p>
      </TableCell>
      <TableCell>{t.is_exempt ? <Badge variant="info">Exempt</Badge> : <Badge variant="secondary">Chargeable</Badge>}</TableCell>
      <TableCell>
        <div className="relative w-32">
          <span className="absolute left-2.5 top-1/2 -translate-y-1/2 text-sm text-muted-foreground">₹</span>
          <Input type="number" min="0" step="1" value={amount} disabled={!isAdmin} invalid={invalid} onChange={(e) => setAmount(e.target.value)} className="pl-6 font-mono" />
        </div>
      </TableCell>
      <TableCell className="font-mono text-xs text-muted-foreground">{formatINR(Number(amount || 0) * 1.18)} incl. GST</TableCell>
      <TableCell className="text-right">
        {isAdmin && (
          <Button size="sm" variant={dirty ? 'default' : 'outline'} disabled={!dirty || invalid} loading={update.isPending} onClick={() => update.mutate({ id: t.id, toll_amount: Number(amount) })}>
            Save
          </Button>
        )}
      </TableCell>
    </TableRow>
  )
}

function Tariffs({ isAdmin }) {
  const q = useVehicleTypes()
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <IndianRupee className="h-4 w-4 text-primary" /> Vehicle-type tariffs
        </CardTitle>
        <CardDescription>Toll charged per pass before GST. Bikes and emergency vehicles are exempt.</CardDescription>
      </CardHeader>
      <CardContent className="px-0">
        {q.error ? (
          <ErrorState error={q.error} onRetry={q.refetch} compact />
        ) : (
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead>Vehicle type</TableHead>
                <TableHead>Category</TableHead>
                <TableHead>Toll amount</TableHead>
                <TableHead>Effective</TableHead>
                <TableHead />
              </TableRow>
            </TableHeader>
            <TableBody>
              {q.isLoading
                ? [0, 1, 2, 3].map((i) => (
                    <TableRow key={i}>
                      <TableCell colSpan={5}>
                        <Skeleton className="h-8" />
                      </TableCell>
                    </TableRow>
                  ))
                : (q.data || []).map((t) => <TariffRow key={t.id} t={t} isAdmin={isAdmin} />)}
            </TableBody>
          </Table>
        )}
      </CardContent>
    </Card>
  )
}

function Profile() {
  const { user } = useAuth()
  const row = (k, v) => (
    <div className="flex justify-between gap-4 border-b py-2.5 text-sm last:border-0">
      <span className="text-muted-foreground">{k}</span>
      <span className="font-medium">{v || '—'}</span>
    </div>
  )
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <User className="h-4 w-4 text-primary" /> Profile
        </CardTitle>
        <CardDescription>Your account details. Ask an administrator to change your role.</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="mb-4 flex items-center gap-4">
          <Avatar name={user?.full_name} className="h-14 w-14 text-lg" />
          <div>
            <p className="text-lg font-semibold">{user?.full_name}</p>
            <StatusBadge value={user?.role} dot={false} />
          </div>
        </div>
        {row('Username', user?.username)}
        {row('Email', user?.email)}
        {row('Phone', user?.phone)}
        {row('Last login', user?.last_login && formatDateTime(user.last_login))}
      </CardContent>
    </Card>
  )
}

function Appearance() {
  const { theme, setTheme } = useTheme()
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Palette className="h-4 w-4 text-primary" /> Appearance
        </CardTitle>
        <CardDescription>Dark mode is recommended for 24×7 control rooms. Saved on this device.</CardDescription>
      </CardHeader>
      <CardContent className="grid max-w-md grid-cols-2 gap-3">
        {[
          { id: 'dark', label: 'Dark', icon: Moon, preview: 'bg-[#0b1220]' },
          { id: 'light', label: 'Light', icon: Sun, preview: 'bg-slate-100' },
        ].map((o) => (
          <button key={o.id} onClick={() => setTheme(o.id)} className={cn('rounded-lg border p-3 text-left transition-colors hover:border-primary/50', theme === o.id && 'border-primary ring-1 ring-primary/40')}>
            <div className={cn('mb-3 h-16 rounded-md border', o.preview)}>
              <div className="m-2 h-2 w-1/2 rounded bg-amber-500/80" />
              <div className="m-2 h-2 w-3/4 rounded bg-slate-400/40" />
            </div>
            <span className="flex items-center gap-2 text-sm font-medium">
              <o.icon className="h-4 w-4" /> {o.label}
            </span>
          </button>
        ))}
      </CardContent>
    </Card>
  )
}

export default function Settings() {
  const { isAdmin } = useAuth()
  const [params, setParams] = useSearchParams()
  const tab = params.get('tab') || 'general'
  return (
    <div>
      <PageHeader icon={SettingsIcon} title="Settings" description="System configuration, tariffs and personal preferences" />
      <Tabs value={tab} onValueChange={(v) => setParams({ tab: v }, { replace: true })}>
        <TabsList className="h-auto flex-wrap">
          <TabsTrigger value="general">
            <Building2 /> General
          </TabsTrigger>
          <TabsTrigger value="tariffs">
            <IndianRupee /> Tariffs
          </TabsTrigger>
          <TabsTrigger value="profile">
            <User /> Profile
          </TabsTrigger>
          <TabsTrigger value="appearance">
            <Palette /> Appearance
          </TabsTrigger>
        </TabsList>
        <TabsContent value="general">
          <GeneralSettings isAdmin={isAdmin} />
        </TabsContent>
        <TabsContent value="tariffs">
          <Tariffs isAdmin={isAdmin} />
        </TabsContent>
        <TabsContent value="profile">
          <Profile />
        </TabsContent>
        <TabsContent value="appearance">
          <Appearance />
        </TabsContent>
      </Tabs>
    </div>
  )
}
