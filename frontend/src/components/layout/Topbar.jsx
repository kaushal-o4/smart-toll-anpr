// Top bar: mobile menu (Sheet sidebar), page title, global plate search (→ Vehicles page),
// IST clock, notification bell, theme toggle and user menu (role badge, profile, logout).
import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { LogOut, Menu, Moon, Search, Settings, Sun, User } from 'lucide-react'
import { useAuth } from '@/context/AuthContext'
import { useTheme } from '@/context/ThemeContext'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Avatar } from '@/components/ui/avatar'
import { Badge } from '@/components/ui/badge'
import { Sheet, SheetContent, SheetTitle } from '@/components/ui/sheet'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import { Tip } from '@/components/ui/tooltip'
import { NotificationBell } from './NotificationBell'
import { SidebarNav } from './Sidebar'
import { Logo } from './Logo'
import { PAGE_TITLES } from '@/lib/nav'
import { normalizePlate } from '@/lib/constants'

function Clock() {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const t = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(t)
  }, [])
  return (
    <div className="hidden text-right font-mono leading-tight xl:block">
      <div className="text-sm font-semibold tabular-nums">{now.toLocaleTimeString('en-IN', { timeZone: 'Asia/Kolkata', hour12: false })}</div>
      <div className="text-[10px] uppercase tracking-wider text-muted-foreground">
        {now.toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', weekday: 'short', day: '2-digit', month: 'short' })} · IST
      </div>
    </div>
  )
}

export function Topbar() {
  const { user, logout } = useAuth()
  const { theme, toggle } = useTheme()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const [q, setQ] = useState('')
  const [mobileOpen, setMobileOpen] = useState(false)
  const title = PAGE_TITLES['/' + pathname.split('/')[1]] || 'TollVision'

  const submit = (e) => {
    e.preventDefault()
    const plate = normalizePlate(q)
    if (!plate) return
    navigate(`/vehicles?search=${encodeURIComponent(plate)}`)
    setQ('')
  }

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b bg-background/80 px-4 backdrop-blur-md sm:px-6">
      <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
        <Button variant="ghost" size="icon" className="lg:hidden" onClick={() => setMobileOpen(true)} aria-label="Open menu">
          <Menu />
        </Button>
        <SheetContent side="left" className="w-72 gap-0 border-sidebar-border bg-sidebar p-0 text-sidebar-foreground">
          <SheetTitle className="sr-only">Navigation</SheetTitle>
          <div className="flex h-16 items-center border-b border-sidebar-border px-4">
            <Logo className="text-white" />
          </div>
          <SidebarNav onNavigate={() => setMobileOpen(false)} />
        </SheetContent>
      </Sheet>

      <h2 className="hidden text-sm font-semibold text-muted-foreground md:block">{title}</h2>

      <form onSubmit={submit} className="relative ml-auto w-full max-w-xs md:ml-6">
        <Search className="absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search plate e.g. MH12AB1234" className="h-9 pl-8 font-mono uppercase placeholder:font-sans placeholder:normal-case" aria-label="Search vehicle by plate number" />
      </form>

      <div className="flex items-center gap-1 sm:gap-2 md:ml-auto">
        <Clock />
        <NotificationBell />
        <Tip label={theme === 'dark' ? 'Light mode' : 'Dark mode'}>
          <Button variant="ghost" size="icon" onClick={toggle} aria-label="Toggle theme">
            {theme === 'dark' ? <Sun className="h-[18px] w-[18px]" /> : <Moon className="h-[18px] w-[18px]" />}
          </Button>
        </Tip>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <button className="flex items-center gap-2 rounded-full p-0.5 pr-2 transition-colors hover:bg-muted focus:outline-none focus-visible:ring-2 focus-visible:ring-ring" aria-label="User menu">
              <Avatar name={user?.full_name || user?.username} />
              <span className="hidden text-left leading-tight sm:block">
                <span className="block max-w-[120px] truncate text-xs font-semibold">{user?.full_name || user?.username}</span>
                <span className="block text-[10px] uppercase tracking-wider text-muted-foreground">{user?.role}</span>
              </span>
            </button>
          </DropdownMenuTrigger>
          <DropdownMenuContent className="w-56">
            <DropdownMenuLabel className="font-normal">
              <p className="text-sm font-semibold">{user?.full_name}</p>
              <p className="truncate text-xs text-muted-foreground">{user?.email}</p>
              <Badge variant={user?.role === 'ADMIN' ? 'default' : 'info'} className="mt-2">
                {user?.role}
              </Badge>
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuItem onSelect={() => navigate('/settings?tab=profile')}>
              <User /> Profile
            </DropdownMenuItem>
            <DropdownMenuItem onSelect={() => navigate('/settings')}>
              <Settings /> Settings
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem
              destructive
              onSelect={async () => {
                await logout()
                navigate('/login', { replace: true })
              }}
            >
              <LogOut /> Sign out
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  )
}
