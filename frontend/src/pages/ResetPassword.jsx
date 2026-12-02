// Reset password: reads ?token= from the URL, validates new password strength + confirmation,
// then POST /auth/reset-password and redirects to login.
import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { toast } from 'sonner'
import { AuthShell } from '@/components/layout/AuthShell'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { FormField } from '@/components/ui/label'
import { authApi } from '@/api/auth'
import { errorMessage } from '@/lib/utils'
import { passwordRule } from '@/lib/constants'

export default function ResetPassword() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const [token, setToken] = useState(params.get('token') || '')
  const [pw, setPw] = useState('')
  const [confirm, setConfirm] = useState('')
  const [errors, setErrors] = useState({})
  const [loading, setLoading] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    const errs = {}
    if (!token) errs.token = 'Reset token is required'
    const r = passwordRule(pw)
    if (r) errs.pw = r
    if (pw !== confirm) errs.confirm = 'Passwords do not match'
    setErrors(errs)
    if (Object.keys(errs).length) return
    setLoading(true)
    try {
      const res = await authApi.resetPassword(token, pw)
      toast.success(res?.message || 'Password updated. Please sign in.')
      navigate('/login', { replace: true })
    } catch (err) {
      setErrors({ server: errorMessage(err) })
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthShell title="Choose a new password" subtitle="Your new password must be different from the previous one.">
      <form onSubmit={submit} className="space-y-4" noValidate>
        {errors.server && <div className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">{errors.server}</div>}
        {!params.get('token') && (
          <FormField label="Reset token" htmlFor="token" error={errors.token}>
            <Input id="token" value={token} onChange={(e) => setToken(e.target.value)} className="font-mono" />
          </FormField>
        )}
        <FormField label="New password" htmlFor="pw" error={errors.pw} hint="Min 8 chars with upper, lower case and a number">
          <Input id="pw" type="password" autoComplete="new-password" value={pw} invalid={!!errors.pw} onChange={(e) => setPw(e.target.value)} />
        </FormField>
        <FormField label="Confirm password" htmlFor="confirm" error={errors.confirm}>
          <Input id="confirm" type="password" autoComplete="new-password" value={confirm} invalid={!!errors.confirm} onChange={(e) => setConfirm(e.target.value)} />
        </FormField>
        <Button type="submit" className="w-full" loading={loading}>
          Update password
        </Button>
      </form>
      <Link to="/login" className="mt-6 inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="h-4 w-4" /> Back to sign in
      </Link>
    </AuthShell>
  )
}
