// Analytics: revenue trend, violations by type, speed histogram (with speed-limit reference line),
// top vehicles, peak hours, 7×24 traffic heatmap (CSS grid) and 7-day forecasts with confidence band.
import { useMemo, useState } from 'react'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { BarChart3, BrainCircuit } from 'lucide-react'
import { useAnalyticsOverview, useHeatmap, usePredictions } from '@/api/analytics'
import { useSettings } from '@/api/system'
import { PageHeader } from '@/components/common/PageHeader'
import { ChartCard, axisProps, chartTooltip, gridProps } from '@/components/common/ChartCard'
import { PlateTag } from '@/components/common/StatusBadge'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Badge } from '@/components/ui/badge'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { DEFAULT_SPEED_LIMIT } from '@/lib/constants'
import { formatINR, formatNumber, hourLabel, shortDate, titleCase } from '@/lib/format'

const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
const legendStyle = { fontSize: 12, color: 'hsl(var(--muted-foreground))' }

function Heatmap({ data }) {
  const { grid, max } = useMemo(() => {
    const g = {}
    let m = 0
    ;(data || []).forEach((d) => {
      const day = String(d.day).slice(0, 3)
      g[`${day}-${d.hour}`] = d.count
      m = Math.max(m, d.count || 0)
    })
    return { grid: g, max: m }
  }, [data])
  return (
    <div className="flex h-full flex-col">
      <div className="overflow-x-auto scrollbar-thin">
        <div className="grid min-w-[640px] gap-[2px]" style={{ gridTemplateColumns: '36px repeat(24, minmax(0, 1fr))' }}>
          <div />
          {Array.from({ length: 24 }, (_, h) => (
            <div key={h} className="text-center text-[9px] text-muted-foreground">
              {h % 3 === 0 ? String(h).padStart(2, '0') : ''}
            </div>
          ))}
          {DAYS.map((day) => (
            <div key={day} className="contents">
              <div className="flex items-center text-[10px] font-medium text-muted-foreground">{day}</div>
              {Array.from({ length: 24 }, (_, h) => {
                const v = grid[`${day}-${h}`] ?? 0
                const t = max ? v / max : 0
                return (
                  <div
                    key={h}
                    title={`${day} ${hourLabel(h)} · ${formatNumber(v)} vehicles`}
                    className="aspect-square rounded-[3px] transition-transform hover:scale-125 hover:ring-1 hover:ring-foreground/60"
                    style={{ background: t ? `hsl(var(--primary) / ${0.08 + t * 0.92})` : 'hsl(var(--muted))' }}
                  />
                )
              })}
            </div>
          ))}
        </div>
      </div>
      <div className="mt-3 flex items-center justify-end gap-2 text-[10px] text-muted-foreground">
        <span>Less</span>
        {[0.1, 0.3, 0.5, 0.75, 1].map((o) => (
          <span key={o} className="h-3 w-3 rounded-[3px]" style={{ background: `hsl(var(--primary) / ${o})` }} />
        ))}
        <span>More (max {formatNumber(max)})</span>
      </div>
    </div>
  )
}

export default function Analytics() {
  const [days, setDays] = useState('30')
  const overview = useAnalyticsOverview(Number(days))
  const heat = useHeatmap(7)
  const pred = usePredictions(7)
  const limit = Number(useSettings().data?.SPEED_LIMIT_KMPH) || DEFAULT_SPEED_LIMIT
  const o = overview.data || {}

  const speedData = (o.speed_distribution || []).map((b) => ({ ...b, lower: Number(String(b.bucket).split(/[-+]/)[0]) }))
  const limitBucket = speedData.find((b) => b.lower >= limit)?.bucket

  // Join the last 14 days of actual revenue with the forecast so the band continues the history.
  const revenueForecast = useMemo(() => {
    const actual = (o.revenue_by_day || []).slice(-14).map((d) => ({ date: d.date, actual: d.revenue }))
    const p = (pred.data?.revenue || []).map((d) => ({ date: d.date, predicted: d.predicted, band: [d.lower, d.upper] }))
    if (actual.length && p.length) {
      const last = actual[actual.length - 1]
      last.predicted = last.actual
      last.band = [last.actual, last.actual]
    }
    return [...actual, ...p]
  }, [o.revenue_by_day, pred.data])

  return (
    <div className="space-y-6">
      <PageHeader
        icon={BarChart3}
        title="Traffic & revenue analytics"
        description="Historical trends, enforcement insights and short-term forecasts"
        actions={
          <Tabs value={days} onValueChange={setDays}>
            <TabsList>
              {['7', '30', '90'].map((d) => (
                <TabsTrigger key={d} value={d}>
                  {d} days
                </TabsTrigger>
              ))}
            </TabsList>
          </Tabs>
        }
      />

      <ChartCard title="Revenue trend" description={`Daily collection over the last ${days} days`} loading={overview.isLoading} error={overview.error} onRetry={overview.refetch} empty={!o.revenue_by_day?.length}>
        <ResponsiveContainer>
          <AreaChart data={o.revenue_by_day} margin={{ left: 0, right: 8, top: 8 }}>
            <defs>
              <linearGradient id="anRev" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="var(--series-1)" stopOpacity={0.3} />
                <stop offset="100%" stopColor="var(--series-1)" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid {...gridProps} />
            <XAxis dataKey="date" tickFormatter={shortDate} {...axisProps} minTickGap={20} />
            <YAxis tickFormatter={(v) => formatINR(v, true)} {...axisProps} width={72} />
            <Tooltip {...chartTooltip} cursor={{ stroke: 'hsl(var(--muted-foreground))', strokeDasharray: '3 3' }} labelFormatter={shortDate} formatter={(v) => [formatINR(v), 'Revenue']} />
            <Area type="monotone" dataKey="revenue" stroke="var(--series-1)" strokeWidth={2} fill="url(#anRev)" />
          </AreaChart>
        </ResponsiveContainer>
      </ChartCard>

      <div className="grid gap-4 lg:grid-cols-2">
        <ChartCard title="Speed distribution" description={`Vehicles per speed band · red bars exceed the ${limit} km/h limit`} loading={overview.isLoading} error={overview.error} empty={!speedData.length}>
          <ResponsiveContainer>
            <BarChart data={speedData} margin={{ left: 0, right: 8, top: 16 }} barCategoryGap={2}>
              <CartesianGrid {...gridProps} />
              <XAxis dataKey="bucket" {...axisProps} />
              <YAxis allowDecimals={false} {...axisProps} width={40} />
              <Tooltip {...chartTooltip} labelFormatter={(b) => `${b} km/h`} formatter={(v) => [formatNumber(v), 'Vehicles']} />
              <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                {speedData.map((b) => (
                  <Cell key={b.bucket} fill={b.lower >= limit ? 'hsl(var(--destructive))' : 'var(--series-1)'} />
                ))}
              </Bar>
              {limitBucket && (
                <ReferenceLine
                  x={limitBucket}
                  stroke="hsl(var(--foreground))"
                  strokeDasharray="4 4"
                  label={{ value: `Limit ${limit} km/h`, position: 'top', fill: 'hsl(var(--foreground))', fontSize: 11 }}
                />
              )}
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Violations by type" description={`Last ${days} days`} loading={overview.isLoading} error={overview.error} empty={!o.violations_by_type?.length}>
          <ResponsiveContainer>
            <BarChart data={(o.violations_by_type || []).map((v) => ({ ...v, label: titleCase(v.type) }))} layout="vertical" margin={{ left: 8, right: 24 }}>
              <CartesianGrid {...gridProps} horizontal={false} vertical />
              <XAxis type="number" allowDecimals={false} {...axisProps} />
              <YAxis type="category" dataKey="label" {...axisProps} width={110} />
              <Tooltip {...chartTooltip} formatter={(v) => [formatNumber(v), 'Violations']} />
              <Bar dataKey="count" fill="hsl(var(--destructive))" radius={[0, 4, 4, 0]} maxBarSize={26} label={{ position: 'right', fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>

      <div className="grid gap-4 lg:grid-cols-5">
        <ChartCard className="lg:col-span-3" title="Traffic heatmap" description="Vehicles by weekday × hour (last 7 days, IST)" loading={heat.isLoading} error={heat.error} onRetry={heat.refetch} empty={!heat.data?.length} height="auto">
          <Heatmap data={heat.data} />
        </ChartCard>
        <ChartCard className="lg:col-span-2" title="Peak hours" description="Average vehicles per hour of day" loading={overview.isLoading} error={overview.error} empty={!o.peak_hours?.length}>
          <ResponsiveContainer>
            <BarChart data={o.peak_hours} margin={{ left: 0, right: 8, top: 8 }}>
              <CartesianGrid {...gridProps} />
              <XAxis dataKey="hour" tickFormatter={(h) => String(h).padStart(2, '0')} {...axisProps} interval={2} />
              <YAxis allowDecimals={false} {...axisProps} width={36} />
              <Tooltip {...chartTooltip} labelFormatter={hourLabel} formatter={(v) => [formatNumber(v), 'Vehicles']} />
              <Bar dataKey="vehicles" fill="var(--series-3)" radius={[4, 4, 0, 0]} maxBarSize={18} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>

      <div className="grid gap-4 lg:grid-cols-5">
        <ChartCard
          className="lg:col-span-3"
          title={
            <span className="flex items-center gap-2">
              <BrainCircuit className="h-4 w-4 text-primary" /> Revenue forecast (next 7 days)
            </span>
          }
          description="Actual (last 14 days) vs predicted with confidence band"
          actions={pred.data?.method && <Badge variant="muted" className="normal-case">{pred.data.method}</Badge>}
          loading={pred.isLoading || overview.isLoading}
          error={pred.error}
          onRetry={pred.refetch}
          empty={!revenueForecast.length}
        >
          <ResponsiveContainer>
            <ComposedChart data={revenueForecast} margin={{ left: 0, right: 8, top: 8 }}>
              <CartesianGrid {...gridProps} />
              <XAxis dataKey="date" tickFormatter={shortDate} {...axisProps} minTickGap={16} />
              <YAxis tickFormatter={(v) => formatINR(v, true)} {...axisProps} width={72} />
              <Tooltip
                {...chartTooltip}
                cursor={{ stroke: 'hsl(var(--muted-foreground))', strokeDasharray: '3 3' }}
                labelFormatter={shortDate}
                formatter={(v, n) => (Array.isArray(v) ? [`${formatINR(v[0], true)} – ${formatINR(v[1], true)}`, 'Confidence band'] : [formatINR(v), n])}
              />
              <Legend wrapperStyle={legendStyle} iconType="plainline" />
              <Area dataKey="band" name="Confidence band" stroke="none" fill="var(--series-2)" fillOpacity={0.18} />
              <Line dataKey="actual" name="Actual" stroke="var(--series-1)" strokeWidth={2} dot={false} />
              <Line dataKey="predicted" name="Predicted" stroke="var(--series-2)" strokeWidth={2} strokeDasharray="5 4" dot={{ r: 3 }} />
            </ComposedChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard className="lg:col-span-2" title="Traffic forecast" description="Predicted vehicles per day" loading={pred.isLoading} error={pred.error} empty={!pred.data?.traffic?.length}>
          <ResponsiveContainer>
            <BarChart data={pred.data?.traffic} margin={{ left: 0, right: 8, top: 8 }}>
              <CartesianGrid {...gridProps} />
              <XAxis dataKey="date" tickFormatter={shortDate} {...axisProps} />
              <YAxis allowDecimals={false} {...axisProps} width={40} />
              <Tooltip {...chartTooltip} labelFormatter={shortDate} formatter={(v) => [formatNumber(Math.round(v)), 'Predicted vehicles']} />
              <Bar dataKey="predicted_vehicles" fill="var(--series-2)" fillOpacity={0.85} radius={[4, 4, 0, 0]} maxBarSize={32} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>

      <ChartCard title="Top vehicles" description={`Most frequent users in the last ${days} days`} loading={overview.isLoading} error={overview.error} empty={!o.top_vehicles?.length} height="auto">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead>#</TableHead>
              <TableHead>Plate</TableHead>
              <TableHead className="text-right">Passes</TableHead>
              <TableHead className="text-right">Total paid</TableHead>
              <TableHead className="w-1/3">Share of passes</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {(o.top_vehicles || []).map((v, i, arr) => (
              <TableRow key={v.vehicle_number}>
                <TableCell className="font-mono text-muted-foreground">{i + 1}</TableCell>
                <TableCell>
                  <PlateTag value={v.vehicle_number} />
                </TableCell>
                <TableCell className="text-right font-mono">{formatNumber(v.passes)}</TableCell>
                <TableCell className="text-right font-mono font-semibold">{formatINR(v.total_paid)}</TableCell>
                <TableCell>
                  <div className="h-1.5 rounded-full bg-muted">
                    <div className="h-full rounded-full bg-primary" style={{ width: `${(v.passes / (arr[0]?.passes || 1)) * 100}%` }} />
                  </div>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </ChartCard>
    </div>
  )
}
