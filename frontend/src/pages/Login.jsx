// Login page: username/email + password (show/hide), Remember me (7-day token), forgot-password link,
// demo credential chips. Redirects back to the page the user originally requested.
import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { Eye, EyeOff, KeyRound, LogIn } from 'lucide-react'
import { toast } from 'sonner'
import { useAuth } from '@/context/AuthContext'
import { AuthShell } from '@/components/layout/AuthShell'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { FormField, Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
import { errorMessage } from '@/lib/utils'

const DEMO = [
  { label: 'Admin', username: 'admin', password: 'Admin@123' },
  { label: 'Operator', username: 'operator', password: 'Operator@123' },
]

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [form, setForm] = useState({ username: '', password: '', remember_me: true })
  const [show, setShow] = useState(false)
  const [errors, setErrors] = useState({})
  const [loading, setLoading] = useState(false)
  const [serverError, setServerError] = useState('')

  const submit = async (e) => {
    e.preventDefault()
    const errs = {}
    if (!form.username.trim()) errs.username = 'Username or email is required'
    if (!form.password) errs.password = 'Password is required'
    setErrors(errs)
    if (Object.keys(errs).length) return
    setLoading(true)
    setServerError('')
    try {
      const user = await login({ ...form, username: form.username.trim() })
      toast.success(`Welcome back, ${user.full_name || user.username}`)
      navigate(location.state?.from?.pathname || '/dashboard', { replace: true })
    } catch (err) {
      setServerError(err?.response?.status === 401 ? 'Invalid username or password' : errorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthShell title="Sign in to the control room" subtitle="Use your TollVision operator or administrator account.">
      <form onSubmit={submit} className="space-y-4" noValidate>
        {serverError && <div className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">{serverError}</div>}
        <FormField label="Username or email" htmlFor="username" error={errors.username}>
          <Input id="username" autoComplete="username" autoFocus value={form.username} invalid={!!errors.username} onChange={(e) => setForm({ ...form, username: e.target.value })} placeholder="admin" />
        </FormField>
        <FormField
          label={
            <span className="flex w-full items-center justify-between">
              Password
              <Link to="/forgot-password" className="text-xs font-medium text-primary hover:underline">
                Forgot password?
              </Link>
            </span>
          }
          htmlFor="password"
          error={errors.password}
        >
          <div className="relative">
            <Input
              id="password"
              type={show ? 'text' : 'password'}
              autoComplete="current-password"
              value={form.password}
              invalid={!!errors.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              className="pr-10"
              placeholder="••••••••"
            />
            <button type="button" onClick={() => setShow((s) => !s)} className="absolute right-2.5 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground" aria-label={show ? 'Hide password' : 'Show password'}>
              {show ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
        </FormField>
        <div className="flex items-center gap-2">
          <Switch id="remember" checked={form.remember_me} onCheckedChange={(v) => setForm({ ...form, remember_me: v })} />
          <Label htmlFor="remember" className="cursor-pointer text-sm text-foreground">
            Remember me for 7 days
          </Label>
        </div>
        <Button type="submit" className="w-full" size="lg" loading={loading}>
          {!loading && <LogIn />} Sign in
        </Button>
      </form>

      <div className="mt-8 rounded-lg border border-dashed p-4">
        <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
          <KeyRound className="h-3.5 w-3.5" /> Demo credentials
        </p>
        <div className="grid grid-cols-2 gap-2">
          {DEMO.map((d) => (
            <button
              key={d.username}
              type="button"
              onClick={() => setForm((f) => ({ ...f, username: d.username, password: d.password }))}
              className="rounded-md border bg-muted/40 px-3 py-2 text-left transition-colors hover:border-primary/50 hover:bg-primary/5"
            >
              <p className="text-xs font-semibold">{d.label}</p>
              <p className="font-mono text-[11px] text-muted-foreground">
                {d.username} / {d.password}
              </p>
            </button>
          ))}
        </div>
      </div>
    </AuthShell>
  )
}
