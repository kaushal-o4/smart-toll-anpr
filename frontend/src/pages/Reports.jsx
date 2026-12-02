// Reports: generate a report (type, PDF/EXCEL/CSV, date range) which downloads immediately,
// plus a paginated history of generated reports with re-download.
import { useState } from 'react'
import { Download, FileSpreadsheet, FileText, FileType2, Sparkles } from 'lucide-react'
import { toast } from 'sonner'
import { downloadReport, useGenerateReport, useReports } from '@/api/reports'
import { useTableState } from '@/hooks/useTableState'
import { PageHeader } from '@/components/common/PageHeader'
import { DataTable } from '@/components/common/DataTable'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { FormField, Label } from '@/components/ui/label'
import { SimpleSelect } from '@/components/ui/select'
import { REPORT_FORMATS, REPORT_TYPES } from '@/lib/constants'
import { formatDate, formatDateTime, isoDay, titleCase } from '@/lib/format'
import { cn, downloadBlob, errorMessage } from '@/lib/utils'

const EXT = { PDF: 'pdf', EXCEL: 'xlsx', CSV: 'csv' }
const ICON = { PDF: FileText, EXCEL: FileSpreadsheet, CSV: FileType2 }

const PRESETS = {
  DAILY: [0, 0],
  WEEKLY: [-6, 0],
  MONTHLY: [-29, 0],
}

function useDownload() {
  const [busy, setBusy] = useState(null)
  const run = async (id, name) => {
    setBusy(id)
    try {
      const { blob, filename } = await downloadReport(id, name)
      downloadBlob(blob, filename)
    } catch (e) {
      toast.error(errorMessage(e, 'Download failed'))
    } finally {
      setBusy(null)
    }
  }
  return { busy, run }
}

export default function Reports() {
  const [form, setForm] = useState({ report_type: 'DAILY', format: 'PDF', date_from: isoDay(0), date_to: isoDay(0) })
  const [error, setError] = useState('')
  const dl = useDownload()
  const generate = useGenerateReport({
    onSuccess: (d, vars) => d?.id && dl.run(d.id, `${vars.report_type.toLowerCase()}_${vars.date_from}_${vars.date_to}.${EXT[vars.format]}`),
  })
  const table = useTableState()
  const query = useReports(table.params)

  const setType = (t) => {
    const p = PRESETS[t]
    setForm((f) => (p ? { ...f, report_type: t, date_from: isoDay(p[0]), date_to: isoDay(p[1]) } : { ...f, report_type: t }))
  }
  const submit = (e) => {
    e.preventDefault()
    if (!form.date_from || !form.date_to) return setError('Select a date range')
    if (form.date_from > form.date_to) return setError('Start date must be before end date')
    setError('')
    generate.mutate(form)
  }

  const columns = [
    {
      key: 'name',
      header: 'Report',
      sortable: true,
      cell: (r) => {
        const Icon = ICON[r.format] || FileText
        return (
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-md bg-primary/10 text-primary">
              <Icon className="h-4 w-4" />
            </div>
            <span className="max-w-[260px] truncate font-medium">{r.name}</span>
          </div>
        )
      },
    },
    { key: 'report_type', header: 'Type', sortable: true, cell: (r) => <Badge variant="secondary">{titleCase(r.report_type)}</Badge> },
    { key: 'format', header: 'Format', cell: (r) => <Badge variant="outline">{r.format}</Badge> },
    { key: 'range', header: 'Period', cell: (r) => <span className="text-xs">{formatDate(r.date_from)} – {formatDate(r.date_to)}</span> },
    { key: 'generated_by', header: 'By', cell: (r) => <span className="text-xs text-muted-foreground">{r.generated_by?.full_name || r.generated_by?.username || r.generated_by_name || '—'}</span> },
    { key: 'created_at', header: 'Generated', sortable: true, cell: (r) => <span className="text-xs text-muted-foreground">{formatDateTime(r.created_at)}</span> },
    {
      key: 'dl',
      header: '',
      className: 'text-right',
      cell: (r) => (
        <Button size="sm" variant="outline" loading={dl.busy === r.id} onClick={() => dl.run(r.id, `${r.name}.${EXT[r.format] || 'bin'}`)}>
          {dl.busy !== r.id && <Download />} Download
        </Button>
      ),
    },
  ]

  return (
    <div className="space-y-6">
      <PageHeader icon={FileText} title="Reports" description="Generate revenue, traffic and enforcement reports for audits" />

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-primary" /> Generate report
          </CardTitle>
          <CardDescription>The file downloads automatically and is saved in the history below.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={submit} className="space-y-4">
            <div>
              <Label>Report type</Label>
              <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
                {REPORT_TYPES.map((t) => (
                  <button
                    key={t}
                    type="button"
                    onClick={() => setType(t)}
                    className={cn(
                      'rounded-md border px-3 py-2.5 text-left text-sm font-medium transition-colors hover:border-primary/50',
                      form.report_type === t ? 'border-primary bg-primary/10 text-primary' : 'bg-muted/20',
                    )}
                  >
                    {titleCase(t)}
                  </button>
                ))}
              </div>
            </div>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <FormField label="Format">
                <SimpleSelect value={form.format} onChange={(v) => setForm({ ...form, format: v })} options={REPORT_FORMATS} />
              </FormField>
              <FormField label="From" htmlFor="df" error={error}>
                <Input id="df" type="date" value={form.date_from} max={form.date_to} onChange={(e) => setForm({ ...form, date_from: e.target.value })} />
              </FormField>
              <FormField label="To" htmlFor="dt">
                <Input id="dt" type="date" value={form.date_to} min={form.date_from} max={isoDay(0)} onChange={(e) => setForm({ ...form, date_to: e.target.value })} />
              </FormField>
              <div className="flex items-end">
                <Button type="submit" className="w-full" loading={generate.isPending}>
                  {!generate.isPending && <Download />} Generate & download
                </Button>
              </div>
            </div>
          </form>
        </CardContent>
      </Card>

      <div>
        <h3 className="mb-3 text-sm font-semibold">Report history</h3>
        <DataTable columns={columns} table={table} query={query} searchPlaceholder="Search reports…" emptyIcon={FileText} emptyTitle="No reports generated yet" emptyDescription="Use the form above to create your first report." />
      </div>
    </div>
  )
}
