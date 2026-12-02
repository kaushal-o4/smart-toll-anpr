// Sidebar navigation config: groups, routes, icons, and which items are ADMIN-only.
import { BarChart3, Bell, Car, FileText, LayoutDashboard, ReceiptIndianRupee, ScrollText, Settings, ShieldAlert, Users, Video, Wallet } from 'lucide-react'

export const NAV_GROUPS = [
  {
    label: 'Overview',
    items: [
      { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
      { to: '/live', label: 'Live Camera', icon: Video },
      { to: '/analytics', label: 'Analytics', icon: BarChart3 },
    ],
  },
  {
    label: 'Operations',
    items: [
      { to: '/vehicles', label: 'Vehicles', icon: Car },
      { to: '/transactions', label: 'Transactions', icon: ReceiptIndianRupee },
      { to: '/violations', label: 'Violations', icon: ShieldAlert },
      { to: '/wallet', label: 'Wallet', icon: Wallet },
    ],
  },
  {
    label: 'Admin',
    items: [
      { to: '/reports', label: 'Reports', icon: FileText },
      { to: '/users', label: 'Users', icon: Users, adminOnly: true },
      { to: '/logs', label: 'Audit Logs', icon: ScrollText, adminOnly: true },
      { to: '/settings', label: 'Settings', icon: Settings },
    ],
  },
  {
    label: 'Inbox',
    items: [{ to: '/notifications', label: 'Notifications', icon: Bell, badge: 'unread' }],
  },
]

export const PAGE_TITLES = Object.fromEntries(NAV_GROUPS.flatMap((g) => g.items.map((i) => [i.to, i.label])))
