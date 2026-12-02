// Notifications inbox: paginated list (live-updated over WebSocket), All/Unread filter,
// mark one as read and mark all as read. Clicking an item with a link navigates to it.
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Bell, CheckCheck, Check } from 'lucide-react'
import { useMarkAllRead, useMarkRead, useNotifications, useUnreadCount } from '@/api/notifications'
import { PageHeader } from '@/components/common/PageHeader'
import { EmptyState, ErrorState } from '@/components/common/States'
import { NotificationIcon } from '@/components/common/NotificationIcon'
import { StatusBadge } from '@/components/common/StatusBadge'
import { Stagger, StaggerItem } from '@/components/common/motion'
import { Card } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { Pagination } from '@/components/ui/pagination'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { formatDateTime, timeAgo } from '@/lib/format'
import { cn } from '@/lib/utils'

export default function Notifications() {
  const navigate = useNavigate()
  const [filter, setFilter] = useState('all')
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(15)
  const q = useNotifications({ page, page_size: pageSize, unread_only: filter === 'unread' ? true : undefined })
  const unread = useUnreadCount().data?.count ?? 0
  const markRead = useMarkRead()
  const markAll = useMarkAllRead()
  const items = q.data?.items || []

  return (
    <div>
      <PageHeader
        icon={Bell}
        title="Notifications"
        description={`${unread} unread · alerts for violations, low balances, unregistered and watch-listed vehicles`}
        actions={
          <Button variant="outline" disabled={!unread} loading={markAll.isPending} onClick={() => markAll.mutate()}>
            {!markAll.isPending && <CheckCheck />} Mark all as read
          </Button>
        }
      />
      <Tabs
        value={filter}
        onValueChange={(v) => {
          setFilter(v)
          setPage(1)
        }}
        className="mb-4"
      >
        <TabsList>
          <TabsTrigger value="all">All</TabsTrigger>
          <TabsTrigger value="unread">Unread {unread > 0 && <span className="rounded-full bg-primary px-1.5 text-[10px] text-primary-foreground">{unread}</span>}</TabsTrigger>
        </TabsList>
      </Tabs>

      <Card className="overflow-hidden">
        {q.isLoading ? (
          <div className="space-y-3 p-4">
            {[0, 1, 2, 3, 4, 5].map((i) => (
              <Skeleton key={i} className="h-16" />
            ))}
          </div>
        ) : q.error ? (
          <ErrorState error={q.error} onRetry={q.refetch} />
        ) : !items.length ? (
          <EmptyState icon={Bell} title={filter === 'unread' ? 'No unread notifications' : 'No notifications yet'} description="New alerts appear here in real time." />
        ) : (
          <Stagger>
            {items.map((n) => (
              <StaggerItem key={n.id}>
                <div className={cn('group flex gap-4 border-b p-4 transition-colors last:border-0 hover:bg-muted/40', !n.is_read && 'bg-primary/[0.04]')}>
                  <NotificationIcon type={n.type} severity={n.severity} className="h-10 w-10" />
                  <button
                    className="min-w-0 flex-1 text-left"
                    onClick={() => {
                      if (!n.is_read) markRead.mutate(n.id)
                      if (n.link) navigate(n.link)
                    }}
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <p className={cn('text-sm', !n.is_read ? 'font-semibold' : 'font-medium')}>{n.title}</p>
                      {n.severity && <StatusBadge value={n.severity} dot={false} />}
                      {!n.is_read && <span className="h-2 w-2 rounded-full bg-primary" />}
                    </div>
                    <p className="mt-0.5 text-sm text-muted-foreground">{n.message}</p>
                    <p className="mt-1 text-xs text-muted-foreground" title={formatDateTime(n.created_at)}>
                      {timeAgo(n.created_at)} · {formatDateTime(n.created_at)}
                    </p>
                  </button>
                  {!n.is_read && (
                    <Button variant="ghost" size="sm" className="self-start opacity-70 group-hover:opacity-100" onClick={() => markRead.mutate(n.id)}>
                      <Check /> Mark read
                    </Button>
                  )}
                </div>
              </StaggerItem>
            ))}
          </Stagger>
        )}
        {q.data && !q.error && items.length > 0 && (
          <div className="border-t px-4">
            <Pagination
              page={page}
              pages={q.data.pages}
              total={q.data.total}
              pageSize={pageSize}
              onPageChange={setPage}
              onPageSizeChange={(s) => {
                setPageSize(s)
                setPage(1)
              }}
            />
          </div>
        )}
      </Card>
    </div>
  )
}
