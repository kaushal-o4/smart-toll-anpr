// Sidebar navigation: grouped links, collapse-to-icons on desktop, ADMIN-only items hidden for OPERATOR,
// unread notification badge and a live system-status footer. `SidebarNav` is reused inside the mobile Sheet.
import { NavLink } from 'react-router-dom'
import { PanelLeftClose, PanelLeftOpen } from 'lucide-react'
import { NAV_GROUPS } from '@/lib/nav'
import { useAuth } from '@/context/AuthContext'
import { useRealtime } from '@/context/RealtimeContext'
import { useUnreadCount } from '@/api/notifications'
import { useHealth } from '@/api/system'
import { Tip } from '@/components/ui/tooltip'
import { Logo } from './Logo'
import { cn } from '@/lib/utils'

export function SidebarNav({ collapsed, onNavigate }) {
  const { isAdmin } = useAuth()
  const unread = useUnreadCount().data?.count ?? 0

  return (
    <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4 scrollbar-thin">
      {NAV_GROUPS.map((group) => {
        const items = group.items.filter((i) => !i.adminOnly || isAdmin)
        if (!items.length) return null
        return (
          <div key={group.label}>
            {!collapsed && <p className="mb-1.5 px-2 text-[10px] font-semibold uppercase tracking-[0.16em] text-sidebar-foreground/45">{group.label}</p>}
            <ul className="space-y-0.5">
              {items.map((item) => {
                const count = item.badge === 'unread' ? unread : 0
                const link = (
                  <NavLink
                    to={item.to}
                    onClick={onNavigate}
                    className={({ isActive }) =>
                      cn(
                        'group relative flex items-center gap-3 rounded-md px-2.5 py-2 text-sm font-medium transition-colors',
                        collapsed && 'justify-center px-0',
                        isActive ? 'bg-primary/15 text-primary' : 'text-sidebar-foreground/75 hover:bg-white/5 hover:text-sidebar-foreground',
                      )
                    }
                  >
                    {({ isActive }) => (
                      <>
                        {isActive && <span className="absolute -left-3 top-1.5 bottom-1.5 w-[3px] rounded-r bg-primary" />}
                        <item.icon className="h-[18px] w-[18px] shrink-0" />
                        {!collapsed && <span className="flex-1 truncate">{item.label}</span>}
                        {count > 0 && (
                          <span
                            className={cn(
                              'rounded-full bg-destructive px-1.5 text-[10px] font-bold leading-4 text-destructive-foreground',
                              collapsed && 'absolute right-1 top-1 px-1',
                            )}
                          >
                            {count > 99 ? '99+' : count}
                          </span>
                        )}
                      </>
                    )}
                  </NavLink>
                )
                return <li key={item.to}>{collapsed ? <Tip label={item.label} side="right">{link}</Tip> : link}</li>
              })}
            </ul>
          </div>
        )
      })}
    </nav>
  )
}

function SystemStatus({ collapsed }) {
  const { connected } = useRealtime()
  const health = useHealth()
  const apiOk = health.data?.status === 'ok'
  const mode = health.data?.ai_mode
  const dot = (ok) => <span className={cn('h-2 w-2 rounded-full', ok ? 'bg-success shadow-[0_0_8px] shadow-success' : 'bg-destructive')} />
  if (collapsed) {
    return (
      <div className="flex justify-center py-3">
        <Tip label={`API ${apiOk ? 'online' : 'offline'} · Live ${connected ? 'connected' : 'reconnecting'}`} side="right">
          <span>{dot(apiOk && connected)}</span>
        </Tip>
      </div>
    )
  }
  return (
    <div className="m-3 space-y-1.5 rounded-md border border-sidebar-border bg-white/[0.02] p-3 text-[11px] text-sidebar-foreground/70">
      <div className="flex items-center justify-between">
        <span className="flex items-center gap-2">{dot(apiOk)} API server</span>
        <span className="font-mono">{health.isLoading ? '…' : apiOk ? 'ONLINE' : 'OFFLINE'}</span>
      </div>
      <div className="flex items-center justify-between">
        <span className="flex items-center gap-2">{dot(connected)} Live feed</span>
        <span className="font-mono">{connected ? 'LIVE' : 'RETRY'}</span>
      </div>
      {mode && (
        <div className="flex items-center justify-between">
          <span className="pl-4">AI engine</span>
          <span className="font-mono uppercase text-primary">{mode}</span>
        </div>
      )}
    </div>
  )
}

export function Sidebar({ collapsed, onToggle }) {
  return (
    <aside
      className={cn(
        'sticky top-0 hidden h-screen shrink-0 flex-col border-r border-sidebar-border bg-sidebar text-sidebar-foreground transition-[width] duration-300 lg:flex',
        collapsed ? 'w-[72px]' : 'w-64',
      )}
    >
      <div className={cn('flex h-16 items-center border-b border-sidebar-border px-4', collapsed ? 'justify-center' : 'justify-between')}>
        <Logo collapsed={collapsed} className="text-white" />
        {!collapsed && (
          <button onClick={onToggle} className="rounded p-1 text-sidebar-foreground/60 hover:bg-white/5 hover:text-sidebar-foreground" aria-label="Collapse sidebar">
            <PanelLeftClose className="h-4 w-4" />
          </button>
        )}
      </div>
      {collapsed && (
        <button onClick={onToggle} className="mx-auto mt-3 rounded p-1.5 text-sidebar-foreground/60 hover:bg-white/5 hover:text-sidebar-foreground" aria-label="Expand sidebar">
          <PanelLeftOpen className="h-4 w-4" />
        </button>
      )}
      <SidebarNav collapsed={collapsed} />
      <div className="border-t border-sidebar-border">
        <SystemStatus collapsed={collapsed} />
      </div>
    </aside>
  )
}
