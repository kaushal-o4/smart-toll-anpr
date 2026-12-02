// Top-bar bell: unread count badge (live via WebSocket invalidation + 30 s polling) and a dropdown
// with the latest notifications, mark-as-read and a link to the full Notifications page.
import { Link, useNavigate } from 'react-router-dom'
import { Bell, CheckCheck } from 'lucide-react'
import { useMarkAllRead, useMarkRead, useNotifications, useUnreadCount } from '@/api/notifications'
import { DropdownMenu, DropdownMenuContent, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { NotificationIcon } from '@/components/common/NotificationIcon'
import { timeAgo } from '@/lib/format'
import { cn } from '@/lib/utils'

export function NotificationBell() {
  const navigate = useNavigate()
  const count = useUnreadCount().data?.count ?? 0
  const list = useNotifications({ page: 1, page_size: 6 })
  const markRead = useMarkRead()
  const markAll = useMarkAllRead()
  const items = list.data?.items ?? []

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" size="icon" className="relative" aria-label={`Notifications (${count} unread)`}>
          <Bell className="h-[18px] w-[18px]" />
          {count > 0 && (
            <span className="absolute right-1 top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-destructive px-1 text-[10px] font-bold text-destructive-foreground ring-2 ring-background">
              {count > 99 ? '99+' : count}
            </span>
          )}
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent className="w-[22rem] p-0">
        <div className="flex items-center justify-between border-b px-4 py-3">
          <div>
            <p className="text-sm font-semibold">Notifications</p>
            <p className="text-xs text-muted-foreground">{count} unread</p>
          </div>
          <Button variant="ghost" size="sm" disabled={!count} onClick={() => markAll.mutate()}>
            <CheckCheck /> Mark all
          </Button>
        </div>
        <div className="max-h-96 overflow-y-auto scrollbar-thin">
          {list.isLoading ? (
            <div className="space-y-3 p-4">
              {[0, 1, 2].map((i) => (
                <Skeleton key={i} className="h-10 w-full" />
              ))}
            </div>
          ) : items.length === 0 ? (
            <p className="p-6 text-center text-sm text-muted-foreground">You're all caught up.</p>
          ) : (
            items.map((n) => (
              <button
                key={n.id}
                onClick={() => {
                  if (!n.is_read) markRead.mutate(n.id)
                  if (n.link) navigate(n.link)
                }}
                className={cn('flex w-full gap-3 border-b px-4 py-3 text-left transition-colors last:border-0 hover:bg-muted/50', !n.is_read && 'bg-primary/[0.04]')}
              >
                <NotificationIcon type={n.type} severity={n.severity} />
                <div className="min-w-0 flex-1">
                  <p className={cn('truncate text-sm', !n.is_read && 'font-semibold')}>{n.title}</p>
                  <p className="line-clamp-2 text-xs text-muted-foreground">{n.message}</p>
                  <p className="mt-1 text-[10px] text-muted-foreground">{timeAgo(n.created_at)}</p>
                </div>
                {!n.is_read && <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-primary" />}
              </button>
            ))
          )}
        </div>
        <Link to="/notifications" className="block border-t px-4 py-2.5 text-center text-xs font-medium text-primary hover:bg-muted/50">
          View all notifications
        </Link>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
