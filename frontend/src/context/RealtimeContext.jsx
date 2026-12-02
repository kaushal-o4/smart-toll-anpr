// Real-time channel: one WebSocket to /ws/notifications?token=<jwt> for the whole app.
// On each pushed event it refreshes the affected react-query caches and shows a toast for
// violations / alerts. Reconnects with exponential backoff (1s → 30s).
import { createContext, useContext, useEffect, useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { tokenStore, wsUrl } from '@/api/client'
import { useAuth } from './AuthContext'
import { formatINR, titleCase } from '@/lib/format'

const RealtimeContext = createContext({ connected: false, lastEvent: null })

export function RealtimeProvider({ children }) {
  const { isAuthenticated } = useAuth()
  const qc = useQueryClient()
  const [connected, setConnected] = useState(false)
  const [lastEvent, setLastEvent] = useState(null)
  const wsRef = useRef(null)

  useEffect(() => {
    if (!isAuthenticated) return
    let closedByUs = false
    let attempt = 0
    let timer = null

    const handle = (msg) => {
      const { event, data = {} } = msg || {}
      setLastEvent({ ...msg, at: Date.now() })
      qc.invalidateQueries({ queryKey: ['notifications'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
      if (event === 'transaction') {
        qc.invalidateQueries({ queryKey: ['transactions'] })
        qc.invalidateQueries({ queryKey: ['detections'] })
      } else if (event === 'violation') {
        qc.invalidateQueries({ queryKey: ['violations'] })
        toast.error(`${titleCase(data.type || 'Violation')} · ${data.vehicle_number || 'Unknown'}`, {
          description: data.description || (data.fine_amount ? `Fine ${formatINR(data.fine_amount)}` : undefined),
        })
      } else if (event === 'notification') {
        const severe = data.severity === 'HIGH' || data.type === 'ALERT'
        if (severe) toast.warning(data.title || 'Alert', { description: data.message })
        else if (data.type === 'WARNING') toast(data.title || 'Notice', { description: data.message })
      }
    }

    const connect = () => {
      const token = tokenStore.access
      if (!token) return
      let ws
      try {
        ws = new WebSocket(wsUrl(`/ws/notifications?token=${encodeURIComponent(token)}`))
      } catch {
        return schedule()
      }
      wsRef.current = ws
      ws.onopen = () => {
        attempt = 0
        setConnected(true)
      }
      ws.onmessage = (e) => {
        try {
          handle(JSON.parse(e.data))
        } catch {
          /* ignore non-JSON pings */
        }
      }
      ws.onclose = () => {
        setConnected(false)
        if (!closedByUs) schedule()
      }
      ws.onerror = () => ws.close()
    }

    const schedule = () => {
      const delay = Math.min(30000, 1000 * 2 ** attempt) + Math.random() * 500
      attempt += 1
      timer = setTimeout(connect, delay)
    }

    connect()
    return () => {
      closedByUs = true
      clearTimeout(timer)
      wsRef.current?.close()
      setConnected(false)
    }
  }, [isAuthenticated, qc])

  return <RealtimeContext.Provider value={{ connected, lastEvent }}>{children}</RealtimeContext.Provider>
}

export const useRealtime = () => useContext(RealtimeContext)
