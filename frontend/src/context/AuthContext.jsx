// Auth provider: holds the logged-in user, exposes login/logout and role helpers (isAdmin).
// Listens for the `tv:logout` event fired by the axios interceptor when refresh fails.
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { tokenStore } from '@/api/client'
import { authApi } from '@/api/auth'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const qc = useQueryClient()
  const [user, setUser] = useState(() => (tokenStore.access ? tokenStore.user : null))

  // Re-validate the stored session once on load (also refreshes role/name changes).
  useEffect(() => {
    if (!tokenStore.access) return
    authApi
      .me()
      .then((u) => {
        setUser(u)
        tokenStore.save({ user: u })
      })
      .catch(() => {})
  }, [])

  useEffect(() => {
    const onLogout = () => {
      setUser((prev) => {
        if (prev) toast.error('Session expired. Please sign in again.')
        return null
      })
      qc.clear()
    }
    window.addEventListener('tv:logout', onLogout)
    return () => window.removeEventListener('tv:logout', onLogout)
  }, [qc])

  const login = useCallback(async ({ username, password, remember_me }) => {
    const data = await authApi.login({ username, password, remember_me })
    tokenStore.save(data, remember_me)
    setUser(data.user)
    return data.user
  }, [])

  const logout = useCallback(async () => {
    try {
      await authApi.logout()
    } catch {
      /* ignore network errors on logout */
    }
    tokenStore.clear()
    setUser(null)
    qc.clear()
  }, [qc])

  const value = useMemo(
    () => ({ user, isAuthenticated: !!user, isAdmin: user?.role === 'ADMIN', login, logout }),
    [user, login, logout],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export const useAuth = () => useContext(AuthContext)
