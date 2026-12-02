// Forgot password: submits email to POST /auth/forgot-password and shows a generic confirmation
// (the backend mock logs the reset token; the reset link is /reset-password?token=...).
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, MailCheck } from 'lucide-react'
import { AuthShell } from '@/components/layout/AuthShell'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { FormField } from '@/components/ui/label'
import { authApi } from '@/api/auth'
import { errorMessage } from '@/lib/utils'

export default function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [sent, setSent] = useState('')

  const submit = async (e) => {
    e.preventDefault()
    if (!/^\S+@\S+\.\S+$/.test(email)) return setError('Enter a valid email address')
    setError('')
    setLoading(true)
    try {
      const res = await authApi.forgotPassword(email.trim())
      setSent(res?.message || 'If the account exists, a reset link has been sent.')
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthShell title="Reset your password" subtitle="Enter the email linked to your account and we'll send a reset link.">
      {sent ? (
        <div className="space-y-4 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-success/10 text-success">
            <MailCheck className="h-6 w-6" />
          </div>
          <p className="text-sm">{sent}</p>
          <p className="text-xs text-muted-foreground">Demo mode: the reset token is printed in the backend log. Open /reset-password?token=&lt;token&gt;.</p>
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-4" noValidate>
          <FormField label="Email" htmlFor="email" error={error}>
            <Input id="email" type="email" autoFocus value={email} invalid={!!error} onChange={(e) => setEmail(e.target.value)} placeholder="you@tollvision.in" />
          </FormField>
          <Button type="submit" className="w-full" loading={loading}>
            Send reset link
          </Button>
        </form>
      )}
      <Link to="/login" className="mt-6 inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="h-4 w-4" /> Back to sign in
      </Link>
    </AuthShell>
  )
}
