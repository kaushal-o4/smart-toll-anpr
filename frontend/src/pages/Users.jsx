// Users (ADMIN only): user table with role badges, active toggle, create/edit modal with validation,
// delete confirm (cannot delete yourself) and the role → permission matrix.
import { useEffect, useMemo, useState } from 'react'
import { Check, KeyRound, MoreHorizontal, Pencil, Plus, Trash2, Users as UsersIcon, X } from 'lucide-react'
import { useDeleteUser, usePermissions, useSaveUser, useToggleUser, useUsers } from '@/api/users'
import { useAuth } from '@/context/AuthContext'
import { useTableState } from '@/hooks/useTableState'
import { PageHeader } from '@/components/common/PageHeader'
import { DataTable } from '@/components/common/DataTable'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { StatusBadge } from '@/components/common/StatusBadge'
import { ErrorState } from '@/components/common/States'
import { Avatar } from '@/components/ui/avatar'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { FormField } from '@/components/ui/label'
import { SimpleSelect } from '@/components/ui/select'
import { Switch } from '@/components/ui/switch'
import { Skeleton } from '@/components/ui/skeleton'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import { passwordRule, ROLES } from '@/lib/constants'
import { formatDateTime, timeAgo, titleCase } from '@/lib/format'

const EMPTY = { full_name: '', email: '', username: '', password: '', role: 'OPERATOR', phone: '' }

function UserDialog({ open, onOpenChange, user }) {
  const [form, setForm] = useState(EMPTY)
  const [errors, setErrors] = useState({})
  const save = useSaveUser({ onSuccess: () => onOpenChange(false) })
  useEffect(() => {
    if (!open) return
    setErrors({})
    setForm(user ? { full_name: user.full_name || '', email: user.email || '', username: user.username || '', password: '', role: user.role, phone: user.phone || '' } : EMPTY)
  }, [open, user])

  const submit = (e) => {
    e.preventDefault()
    const errs = {}
    if (form.full_name.trim().length < 2) errs.full_name = 'Full name is required'
    if (!/^\S+@\S+\.\S+$/.test(form.email)) errs.email = 'Valid email required'
    if (!/^[a-zA-Z0-9_.]{3,30}$/.test(form.username)) errs.username = '3–30 letters, numbers, _ or .'
    if (!user || form.password) {
      const r = passwordRule(form.password)
      if (r) errs.password = r
    }
    if (form.phone && !/^(\+91)?[6-9]\d{9}$/.test(form.phone.replace(/\s/g, ''))) errs.phone = 'Valid 10-digit Indian mobile'
    setErrors(errs)
    if (Object.keys(errs).length) return
    const body = { ...form, phone: form.phone || null }
    if (user && !form.password) delete body.password
    save.mutate(user ? { id: user.id, ...body } : body)
  }
  const f = (k, label, props = {}) => (
    <FormField label={label} htmlFor={`u-${k}`} error={errors[k]}>
      <Input id={`u-${k}`} value={form[k]} invalid={!!errors[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })} {...props} />
    </FormField>
  )
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-lg">
        <DialogHeader>
          <DialogTitle>{user ? 'Edit user' : 'Create user'}</DialogTitle>
          <DialogDescription>{user ? 'Leave password blank to keep the current one.' : 'The user can sign in immediately.'}</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2" noValidate>
          {f('full_name', 'Full name *')}
          {f('username', 'Username *', { autoComplete: 'off' })}
          {f('email', 'Email *', { type: 'email' })}
          {f('phone', 'Phone')}
          {f('password', user ? 'New password' : 'Password *', { type: 'password', autoComplete: 'new-password' })}
          <FormField label="Role *">
            <SimpleSelect value={form.role} onChange={(v) => setForm({ ...form, role: v })} options={ROLES} />
          </FormField>
          <DialogFooter className="sm:col-span-2">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={save.isPending}>
              {user ? 'Save changes' : 'Create user'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

/** Accepts {ROLE: [perm,...]} or {ROLE: {perm: bool}} or {roles, permissions, matrix}. */
function PermissionMatrix() {
  const q = usePermissions()
  const { roles, perms, has } = useMemo(() => {
    const raw = q.data?.matrix || q.data || {}
    const roles = Object.keys(raw).filter((k) => typeof raw[k] === 'object')
    const set = new Set()
    roles.forEach((r) => (Array.isArray(raw[r]) ? raw[r] : Object.keys(raw[r])).forEach((p) => set.add(p)))
    const has = (r, p) => (Array.isArray(raw[r]) ? raw[r].includes(p) || raw[r].includes('*') : !!raw[r]?.[p])
    return { roles, perms: [...set], has }
  }, [q.data])
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <KeyRound className="h-4 w-4 text-primary" /> Permission matrix
        </CardTitle>
        <CardDescription>Role-based access control enforced by the API</CardDescription>
      </CardHeader>
      <CardContent className="px-0">
        {q.isLoading ? (
          <div className="px-5">
            <Skeleton className="h-40" />
          </div>
        ) : q.error ? (
          <ErrorState error={q.error} onRetry={q.refetch} compact />
        ) : (
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead>Permission</TableHead>
                {roles.map((r) => (
                  <TableHead key={r} className="text-center">
                    {r}
                  </TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              {perms.map((p) => (
                <TableRow key={p}>
                  <TableCell className="font-mono text-xs">{titleCase(p.replace(/[:.]/g, ' '))}</TableCell>
                  {roles.map((r) => (
                    <TableCell key={r} className="text-center">
                      {has(r, p) ? <Check className="mx-auto h-4 w-4 text-success" aria-label="allowed" /> : <X className="mx-auto h-4 w-4 text-muted-foreground/50" aria-label="denied" />}
                    </TableCell>
                  ))}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </CardContent>
    </Card>
  )
}

export default function Users() {
  const { user: me } = useAuth()
  const table = useTableState({ filters: { role: '' } })
  const query = useUsers(table.params)
  const toggle = useToggleUser()
  const del = useDeleteUser()
  const [editing, setEditing] = useState(null)
  const [deleting, setDeleting] = useState(null)

  const columns = [
    {
      key: 'full_name',
      header: 'User',
      sortable: true,
      cell: (u) => (
        <div className="flex items-center gap-3">
          <Avatar name={u.full_name} />
          <div>
            <p className="font-medium">
              {u.full_name} {u.id === me?.id && <span className="text-xs text-muted-foreground">(you)</span>}
            </p>
            <p className="text-xs text-muted-foreground">@{u.username}</p>
          </div>
        </div>
      ),
    },
    { key: 'email', header: 'Email', sortable: true, cell: (u) => <span className="text-sm">{u.email}</span> },
    { key: 'phone', header: 'Phone', cell: (u) => <span className="text-xs text-muted-foreground">{u.phone || '—'}</span> },
    { key: 'role', header: 'Role', sortable: true, cell: (u) => <StatusBadge value={u.role} dot={false} /> },
    {
      key: 'is_active',
      header: 'Active',
      cell: (u) => <Switch variant="success" checked={!!u.is_active} disabled={u.id === me?.id || toggle.isPending} onCheckedChange={() => toggle.mutate(u.id)} aria-label="Toggle active" />,
    },
    { key: 'last_login', header: 'Last login', sortable: true, cell: (u) => <span className="text-xs text-muted-foreground" title={formatDateTime(u.last_login)}>{u.last_login ? timeAgo(u.last_login) : 'Never'}</span> },
    {
      key: 'actions',
      header: '',
      className: 'text-right',
      cell: (u) => (
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon-sm" aria-label="Row actions">
              <MoreHorizontal />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent>
            <DropdownMenuItem onSelect={() => setEditing(u)}>
              <Pencil /> Edit
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem destructive disabled={u.id === me?.id} onSelect={() => setDeleting(u)}>
              <Trash2 /> Delete
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      ),
    },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        icon={UsersIcon}
        title="User management"
        description="Control-room accounts and role-based access"
        actions={
          <Button onClick={() => setEditing({})}>
            <Plus /> Add user
          </Button>
        }
      />
      <DataTable
        columns={columns}
        table={table}
        query={query}
        searchPlaceholder="Search name, username, email…"
        emptyIcon={UsersIcon}
        rowClassName={(u) => (!u.is_active ? 'opacity-60' : '')}
        toolbar={<SimpleSelect className="w-[140px]" value={table.filters.role} onChange={(v) => table.setFilter('role', v)} allLabel="All roles" options={ROLES} />}
      />
      <PermissionMatrix />
      <UserDialog open={!!editing} onOpenChange={(o) => !o && setEditing(null)} user={editing?.id ? editing : null} />
      <ConfirmDialog
        open={!!deleting}
        onOpenChange={(o) => !o && setDeleting(null)}
        destructive
        title="Delete user?"
        description={`${deleting?.full_name} (@${deleting?.username}) will lose access permanently.`}
        confirmLabel="Delete user"
        loading={del.isPending}
        onConfirm={async () => {
          await del.mutateAsync(deleting.id).catch(() => {})
          setDeleting(null)
        }}
      />
    </div>
  )
}
