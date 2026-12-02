// Dashboard: today's KPIs, revenue trend (7/14/30 days), hourly traffic, vehicle-type donut,
// recent transactions and alerts. Every query auto-refreshes every 10 s (see api/dashboard.js).
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { AlertTriangle, ArrowRight, Camera, Car, Gauge, IndianRupee, LayoutDashboard, ReceiptIndianRupee, ShieldAlert } from 'lucide-react'
import { useAlerts, useDashboardStats, useHourlyTraffic, useRecentTransactions, useRevenueChart, useVehicleDistribution } from '@/api/dashboard'
import { PageHeader } from '@/components/common/PageHeader'
import { StatCard } from '@/components/common/StatCard'
import { ChartCard, axisProps, chartTooltip, gridProps } from '@/components/common/ChartCard'
import { Stagger, StaggerItem } from '@/components/common/motion'
import { SimulateButton } from '@/components/common/SimulateButton'
import { PlateTag, StatusBadge } from '@/components/common/StatusBadge'
import { EmptyState, ErrorState } from '@/components/common/States'
import { NotificationIcon } from '@/components/common/NotificationIcon'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { CHART_COLORS } from '@/lib/constants'
import { formatINR, formatNumber, formatTime, hourLabel, shortDate, timeAgo } from '@/lib/format'

export default function Dashboard() {
  const [days, setDays] = useState('7')
  const stats = useDashboardStats()
  const revenue = useRevenueChart(Number(days))
  const hourly = useHourlyTraffic()
  const dist = useVehicleDistribution()
  const recent = useRecentTransactions(8)
  const alerts = useAlerts(6)
  const s = stats.data || {}
  const distTotal = (dist.data || []).reduce((a, d) => a + (d.count || 0), 0)
  const currentHour = Number(new Date().toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', hour: 'numeric', hour12: false }))

  return (
    <div className="space-y-6">
      <PageHeader
        icon={LayoutDashboard}
        title="Plaza overview"
        description="Live toll, traffic and enforcement summary for today · refreshes every 10 seconds"
        actions={<SimulateButton />}
      />

      {stats.error && <ErrorState error={stats.error} onRetry={stats.refetch} compact />}

      <Stagger className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-6">
        <StaggerItem>
          <StatCard label="Today's vehicles" value={formatNumber(s.today_vehicles)} icon={Car} tone="info" change={s.vehicles_change_pct} sub="vs yesterday" loading={stats.isLoading} />
        </StaggerItem>
        <StaggerItem>
          <StatCard label="Revenue" value={formatINR(s.today_revenue, true)} icon={IndianRupee} tone="primary" change={s.revenue_change_pct} sub="vs yesterday" loading={stats.isLoading} />
        </StaggerItem>
        <StaggerItem>
          <StatCard label="Transactions" value={formatNumber(s.today_transactions)} icon={ReceiptIndianRupee} tone="success" sub={`${formatNumber(s.pending_payments)} payments pending overall`} loading={stats.isLoading} />
        </StaggerItem>
        <StaggerItem>
          <StatCard label="Violations" value={formatNumber(s.today_violations)} icon={ShieldAlert} tone="destructive" sub="today" loading={stats.isLoading} />
        </StaggerItem>
        <StaggerItem>
          <StatCard label="Overspeed" value={formatNumber(s.overspeed_today)} icon={Gauge} tone="warning" sub="e-challans issued" loading={stats.isLoading} />
        </StaggerItem>
        <StaggerItem>
          <StatCard
            label="Active cameras"
            value={`${s.active_cameras ?? 0} / ${s.total_cameras ?? 0}`}
            icon={Camera}
            tone={s.active_cameras < s.total_cameras ? 'warning' : 'success'}
            sub={s.active_cameras < s.total_cameras ? `${s.total_cameras - s.active_cameras} offline` : 'all online'}
            loading={stats.isLoading}
          />
        </StaggerItem>
      </Stagger>

      <div className="grid gap-4 xl:grid-cols-3">
        <ChartCard
          className="xl:col-span-2"
          title="Revenue trend"
          description={`Toll + fines collected per day (last ${days} days)`}
          loading={revenue.isLoading}
          error={revenue.error}
          onRetry={revenue.refetch}
          empty={!revenue.data?.length}
          actions={
            <Tabs value={days} onValueChange={setDays}>
              <TabsList>
                {['7', '14', '30'].map((d) => (
                  <TabsTrigger key={d} value={d}>
                    {d}D
                  </TabsTrigger>
                ))}
              </TabsList>
            </Tabs>
          }
        >
          <ResponsiveContainer>
            <AreaChart data={revenue.data} margin={{ left: 0, right: 8, top: 8 }}>
              <defs>
                <linearGradient id="revFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="var(--series-1)" stopOpacity={0.35} />
                  <stop offset="100%" stopColor="var(--series-1)" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid {...gridProps} />
              <XAxis dataKey="date" tickFormatter={shortDate} {...axisProps} minTickGap={16} />
              <YAxis tickFormatter={(v) => formatINR(v, true)} {...axisProps} width={72} />
              <Tooltip
                {...chartTooltip}
                cursor={{ stroke: 'hsl(var(--muted-foreground))', strokeDasharray: '3 3' }}
                labelFormatter={shortDate}
                formatter={(v, n, p) => (n === 'revenue' ? [formatINR(v), 'Revenue'] : [formatNumber(p.payload.transactions), 'Transactions'])}
              />
              <Area type="monotone" dataKey="revenue" stroke="var(--series-1)" strokeWidth={2} fill="url(#revFill)" activeDot={{ r: 4, strokeWidth: 2, stroke: 'hsl(var(--card))' }} />
            </AreaChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Vehicle mix" description="Passes by vehicle class (last 30 days)" loading={dist.isLoading} error={dist.error} onRetry={dist.refetch} empty={!distTotal}>
          <div className="flex h-full flex-col">
            <div className="relative min-h-0 flex-1">
              <ResponsiveContainer>
                <PieChart>
                  <Pie data={dist.data} dataKey="count" nameKey="name" innerRadius="62%" outerRadius="90%" paddingAngle={2} stroke="hsl(var(--card))" strokeWidth={2}>
                    {(dist.data || []).map((d, i) => (
                      <Cell key={d.type} fill={CHART_COLORS[i % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip {...chartTooltip} formatter={(v, n) => [`${formatNumber(v)} (${((v / distTotal) * 100).toFixed(1)}%)`, n]} />
                </PieChart>
              </ResponsiveContainer>
              <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
                <span className="font-mono text-2xl font-bold">{formatNumber(distTotal)}</span>
                <span className="text-[10px] uppercase tracking-wider text-muted-foreground">vehicles</span>
              </div>
            </div>
            <ul className="mt-2 grid grid-cols-2 gap-x-3 gap-y-1 text-xs">
              {(dist.data || []).map((d, i) => (
                <li key={d.type} className="flex items-center gap-2">
                  <span className="h-2.5 w-2.5 rounded-sm" style={{ background: CHART_COLORS[i % CHART_COLORS.length] }} />
                  <span className="flex-1 truncate text-muted-foreground">{d.name}</span>
                  <span className="font-mono">{formatNumber(d.count)}</span>
                </li>
              ))}
            </ul>
          </div>
        </ChartCard>
      </div>

      <div className="grid gap-4 xl:grid-cols-3">
        <ChartCard
          className="xl:col-span-2"
          title="Hourly traffic"
          description="Vehicles detected per hour today (IST) · current hour highlighted"
          loading={hourly.isLoading}
          error={hourly.error}
          onRetry={hourly.refetch}
          empty={!hourly.data?.length}
          height={240}
        >
          <ResponsiveContainer>
            <BarChart data={hourly.data} margin={{ left: 0, right: 8, top: 8 }}>
              <CartesianGrid {...gridProps} />
              <XAxis dataKey="hour" tickFormatter={(h) => String(h).padStart(2, '0')} {...axisProps} interval={1} />
              <YAxis allowDecimals={false} {...axisProps} width={36} />
              <Tooltip {...chartTooltip} labelFormatter={hourLabel} formatter={(v) => [formatNumber(v), 'Vehicles']} />
              <Bar dataKey="vehicles" radius={[4, 4, 0, 0]} maxBarSize={22}>
                {(hourly.data || []).map((d) => (
                  <Cell key={d.hour} fill={d.hour === currentHour ? 'hsl(var(--primary))' : 'var(--series-1)'} fillOpacity={d.hour === currentHour ? 1 : 0.75} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <Card className="flex flex-col">
          <CardHeader className="flex-row items-center justify-between space-y-0">
            <CardTitle className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-warning" /> Alerts
            </CardTitle>
            <Button asChild variant="ghost" size="sm">
              <Link to="/notifications">
                View all <ArrowRight />
              </Link>
            </Button>
          </CardHeader>
          <CardContent className="flex-1 space-y-1">
            {alerts.isLoading ? (
              [0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-12 w-full" />)
            ) : alerts.error ? (
              <ErrorState error={alerts.error} onRetry={alerts.refetch} compact />
            ) : !alerts.data?.length ? (
              <EmptyState title="No alerts" description="All lanes operating normally." compact />
            ) : (
              alerts.data.map((n) => (
                <div key={n.id} className="flex gap-3 rounded-md p-2 transition-colors hover:bg-muted/50">
                  <NotificationIcon type={n.type} severity={n.severity} />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <p className="truncate text-sm font-medium">{n.title}</p>
                      <span className="shrink-0 text-[10px] text-muted-foreground">{timeAgo(n.created_at)}</span>
                    </div>
                    <p className="line-clamp-1 text-xs text-muted-foreground">{n.message}</p>
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex-row items-center justify-between space-y-0">
          <CardTitle>Recent transactions</CardTitle>
          <Button asChild variant="ghost" size="sm">
            <Link to="/transactions">
              All transactions <ArrowRight />
            </Link>
          </Button>
        </CardHeader>
        <CardContent className="px-0 pb-2">
          {recent.error ? (
            <ErrorState error={recent.error} onRetry={recent.refetch} compact />
          ) : (
            <Table>
              <TableHeader>
                <TableRow className="hover:bg-transparent">
                  {['Time', 'Plate', 'Owner', 'Class', 'Lane', 'Speed', 'Method', 'Amount', 'Status'].map((h) => (
                    <TableHead key={h}>{h}</TableHead>
                  ))}
                </TableRow>
              </TableHeader>
              <TableBody>
                {recent.isLoading ? (
                  [0, 1, 2, 3, 4].map((i) => (
                    <TableRow key={i}>
                      <TableCell colSpan={9}>
                        <Skeleton className="h-5 w-full" />
                      </TableCell>
                    </TableRow>
                  ))
                ) : !recent.data?.length ? (
                  <TableRow>
                    <TableCell colSpan={9}>
                      <EmptyState title="No transactions yet" description="Click “Simulate traffic” to generate some." compact />
                    </TableCell>
                  </TableRow>
                ) : (
                  recent.data.map((t) => (
                    <TableRow key={t.id}>
                      <TableCell className="font-mono text-xs text-muted-foreground">{formatTime(t.created_at)}</TableCell>
                      <TableCell>
                        <PlateTag value={t.vehicle_number} />
                      </TableCell>
                      <TableCell className="max-w-[160px] truncate">{t.owner_name || 'UNKNOWN'}</TableCell>
                      <TableCell className="text-xs">{t.vehicle_type_code?.replace('_', ' ')}</TableCell>
                      <TableCell className="text-xs text-muted-foreground">{t.camera?.code || '—'}</TableCell>
                      <TableCell className="font-mono text-xs">{t.speed_kmph != null ? `${Math.round(t.speed_kmph)} km/h` : '—'}</TableCell>
                      <TableCell className="text-xs">{t.payment_method}</TableCell>
                      <TableCell className="font-mono font-semibold">{formatINR(t.total_amount)}</TableCell>
                      <TableCell>
                        <StatusBadge value={t.status} />
                      </TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
