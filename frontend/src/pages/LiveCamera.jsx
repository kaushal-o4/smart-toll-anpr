// Live Camera: camera grid with status/FPS/resolution, big MJPEG view of the selected camera (snapshot
// fallback + refresh), snapshot download, speed panel, live detection feed (polled every 3 s), simulate
// button, and "upload an image for ANPR" with the pipeline result.
import { useEffect, useMemo, useRef, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Camera, CameraOff, Download, Gauge, ImageUp, Loader2, RefreshCw, ScanLine, Upload, Video, Wifi, WifiOff } from 'lucide-react'
import { toast } from 'sonner'
import { fetchSnapshot, snapshotUrl, streamUrl, useCameras, useLiveDetections, useUploadDetection } from '@/api/cameras'
import { useSettings } from '@/api/system'
import { PageHeader } from '@/components/common/PageHeader'
import { SimulateButton } from '@/components/common/SimulateButton'
import { PlateTag, StatusBadge } from '@/components/common/StatusBadge'
import { EmptyState, ErrorState } from '@/components/common/States'
import { Stagger, StaggerItem } from '@/components/common/motion'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { SimpleSelect } from '@/components/ui/select'
import { Badge } from '@/components/ui/badge'
import { DEFAULT_SPEED_LIMIT } from '@/lib/constants'
import { formatINR, formatTime, titleCase } from '@/lib/format'
import { cn, downloadBlob, errorMessage } from '@/lib/utils'

/** Normalise a /detections/live item (backend may use slightly different field names). */
const det = (d) => ({
  id: d.id ?? `${d.timestamp || d.created_at}-${d.vehicle_number || d.normalized_plate}`,
  plate: d.vehicle_number || d.normalized_plate || d.plate || d.vehicle_number_raw,
  cls: d.vehicle_class || d.vehicle_type_code || d.vehicle_type,
  confidence: Number(d.plate_confidence ?? d.confidence ?? 0),
  speed: d.speed_kmph != null ? Number(d.speed_kmph) : null,
  time: d.timestamp || d.created_at,
  camera: d.camera_code || d.camera?.code,
  status: d.status,
  plateValid: d.plate_valid,
})

function CameraView({ camera }) {
  const [mode, setMode] = useState('stream') // stream | snapshot
  const [nonce, setNonce] = useState(() => Date.now())
  const [loaded, setLoaded] = useState(false)
  const [failed, setFailed] = useState(false)
  const [downloading, setDownloading] = useState(false)

  useEffect(() => {
    setMode('stream')
    setLoaded(false)
    setFailed(false)
    setNonce(Date.now())
  }, [camera?.id])

  if (!camera) return <Skeleton className="aspect-video w-full" />
  const offline = camera.status !== 'ONLINE'
  const src = mode === 'stream' ? streamUrl(camera.id, nonce) : snapshotUrl(camera.id, nonce)

  const onError = () => {
    if (mode === 'stream') {
      setMode('snapshot')
      setLoaded(false)
    } else setFailed(true)
  }
  const refresh = () => {
    setFailed(false)
    setLoaded(false)
    setNonce(Date.now())
  }
  const download = async () => {
    setDownloading(true)
    try {
      const blob = await fetchSnapshot(camera.id)
      downloadBlob(blob, `${camera.code}_${new Date().toISOString().replace(/[:.]/g, '-')}.jpg`)
    } catch (e) {
      toast.error(errorMessage(e, 'Snapshot failed'))
    } finally {
      setDownloading(false)
    }
  }

  return (
    <Card className="overflow-hidden">
      <div className="relative aspect-video w-full overflow-hidden bg-black">
        {!failed && <img key={src} src={src} alt={`${camera.name} feed`} onLoad={() => setLoaded(true)} onError={onError} className={cn('h-full w-full object-contain transition-opacity', loaded ? 'opacity-100' : 'opacity-0')} />}
        {!loaded && !failed && (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 text-white/60">
            <Loader2 className="h-6 w-6 animate-spin" />
            <span className="text-xs">Connecting to {camera.code}…</span>
          </div>
        )}
        {failed && (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 text-white/70">
            <CameraOff className="h-10 w-10" />
            <p className="text-sm">{offline ? `Camera is ${camera.status.toLowerCase()}` : 'Feed unavailable'}</p>
            <Button size="sm" variant="secondary" onClick={refresh}>
              <RefreshCw /> Retry
            </Button>
          </div>
        )}
        {/* HUD overlay */}
        <div className="pointer-events-none absolute inset-0">
          <div className="absolute inset-x-0 top-0 h-16 animate-scan bg-gradient-to-b from-info/10 to-transparent" />
          {['left-3 top-3 border-l-2 border-t-2', 'right-3 top-3 border-r-2 border-t-2', 'left-3 bottom-3 border-l-2 border-b-2', 'right-3 bottom-3 border-r-2 border-b-2'].map((c) => (
            <span key={c} className={cn('absolute h-5 w-5 border-primary/80', c)} />
          ))}
          <div className="absolute left-6 top-5 flex items-center gap-2 rounded bg-black/60 px-2 py-1 font-mono text-[11px] text-white">
            <span className={cn('h-2 w-2 rounded-full', mode === 'stream' && loaded ? 'animate-pulse bg-red-500' : 'bg-amber-400')} />
            {mode === 'stream' ? 'LIVE' : 'SNAPSHOT'} · {camera.code}
          </div>
          <div className="absolute right-6 top-5 rounded bg-black/60 px-2 py-1 font-mono text-[11px] text-white">
            {camera.resolution || '—'} · {camera.fps ?? '—'} FPS
          </div>
        </div>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 border-t p-3">
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold">{camera.name}</p>
          <p className="truncate text-xs text-muted-foreground">
            {camera.location || 'Toll plaza'} {camera.lane ? `· Lane ${camera.lane}` : ''}
          </p>
        </div>
        <div className="flex gap-2">
          {mode === 'snapshot' && (
            <Button size="sm" variant="outline" onClick={() => { setMode('stream'); refresh() }}>
              <Video /> Try live
            </Button>
          )}
          <Button size="sm" variant="outline" onClick={refresh}>
            <RefreshCw /> Refresh
          </Button>
          <Button size="sm" variant="secondary" onClick={download} loading={downloading}>
            {!downloading && <Download />} Snapshot
          </Button>
        </div>
      </div>
    </Card>
  )
}

function SpeedPanel({ detections, limit }) {
  const speeds = detections.map((d) => d.speed).filter((s) => s != null)
  const current = speeds[0] ?? null
  const avg = speeds.length ? speeds.reduce((a, b) => a + b, 0) / speeds.length : null
  const over = current != null && current > limit
  const pct = current != null ? Math.min(current / (limit * 2), 1) : 0
  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="flex items-center gap-2">
          <Gauge className="h-4 w-4 text-primary" /> Speed monitor
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-3 gap-3 text-center">
          <div className={cn('rounded-md border p-3', over ? 'border-destructive/50 bg-destructive/10' : 'bg-muted/30')}>
            <p className="text-[10px] uppercase tracking-wider text-muted-foreground">Current</p>
            <p className={cn('mt-1 font-mono text-2xl font-bold tabular-nums', over && 'text-destructive')}>{current != null ? Math.round(current) : '—'}</p>
            <p className="text-[10px] text-muted-foreground">km/h</p>
          </div>
          <div className="rounded-md border bg-muted/30 p-3">
            <p className="text-[10px] uppercase tracking-wider text-muted-foreground">Average</p>
            <p className="mt-1 font-mono text-2xl font-bold tabular-nums">{avg != null ? avg.toFixed(1) : '—'}</p>
            <p className="text-[10px] text-muted-foreground">last {speeds.length}</p>
          </div>
          <div className="rounded-md border border-primary/40 bg-primary/5 p-3">
            <p className="text-[10px] uppercase tracking-wider text-muted-foreground">Limit</p>
            <p className="mt-1 font-mono text-2xl font-bold tabular-nums text-primary">{limit}</p>
            <p className="text-[10px] text-muted-foreground">km/h</p>
          </div>
        </div>
        <div className="mt-4">
          <div className="relative h-2 overflow-hidden rounded-full bg-muted">
            <motion.div className={cn('h-full rounded-full', over ? 'bg-destructive' : 'bg-success')} animate={{ width: `${pct * 100}%` }} transition={{ type: 'spring', stiffness: 80 }} />
            <span className="absolute inset-y-0 left-1/2 w-0.5 bg-foreground/70" title="Speed limit" />
          </div>
          <div className="mt-1 flex justify-between text-[10px] text-muted-foreground">
            <span>0</span>
            <span>limit {limit}</span>
            <span>{limit * 2}+</span>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}

function DetectionFeed({ query, limit }) {
  const items = (query.data || []).map(det)
  return (
    <Card className="flex flex-col">
      <CardHeader className="flex-row items-center justify-between space-y-0 pb-3">
        <div>
          <CardTitle className="flex items-center gap-2">
            <ScanLine className="h-4 w-4 text-info" /> Live detections
          </CardTitle>
          <CardDescription className="mt-1">Polling every 3 s</CardDescription>
        </div>
        {query.isFetching && <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />}
      </CardHeader>
      <CardContent className="max-h-[520px] flex-1 overflow-y-auto px-3 scrollbar-thin">
        {query.isLoading ? (
          <div className="space-y-2">
            {[0, 1, 2, 3, 4].map((i) => (
              <Skeleton key={i} className="h-16 w-full" />
            ))}
          </div>
        ) : query.error ? (
          <ErrorState error={query.error} onRetry={query.refetch} compact />
        ) : !items.length ? (
          <EmptyState icon={ScanLine} title="No detections yet" description="Start the AI module or click Simulate traffic." compact />
        ) : (
          <ul className="space-y-2">
            <AnimatePresence initial={false}>
              {items.map((d) => {
                const over = d.speed != null && d.speed > limit
                const conf = Math.round((d.confidence > 1 ? d.confidence / 100 : d.confidence) * 100)
                return (
                  <motion.li
                    key={d.id}
                    layout
                    initial={{ opacity: 0, x: 16 }}
                    animate={{ opacity: 1, x: 0 }}
                    exit={{ opacity: 0 }}
                    className={cn('rounded-md border p-2.5', over ? 'border-destructive/40 bg-destructive/5' : 'bg-muted/20')}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <PlateTag value={d.plate} />
                      <span className={cn('font-mono text-sm font-bold tabular-nums', over ? 'text-destructive' : 'text-foreground')}>{d.speed != null ? `${Math.round(d.speed)} km/h` : '—'}</span>
                    </div>
                    <div className="mt-2 flex items-center gap-2 text-[11px] text-muted-foreground">
                      <span className="font-medium text-foreground">{titleCase(d.cls || 'vehicle')}</span>
                      {d.camera && <span>· {d.camera}</span>}
                      <span className="ml-auto font-mono">{formatTime(d.time)}</span>
                    </div>
                    <div className="mt-1.5 flex items-center gap-2">
                      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted">
                        <div className={cn('h-full rounded-full', conf >= 80 ? 'bg-success' : conf >= 60 ? 'bg-warning' : 'bg-destructive')} style={{ width: `${conf}%` }} />
                      </div>
                      <span className="w-14 text-right font-mono text-[10px] text-muted-foreground">{conf}% conf</span>
                    </div>
                    {(over || d.plateValid === false || d.status) && (
                      <div className="mt-1.5 flex flex-wrap gap-1">
                        {over && <Badge variant="destructive">Overspeed</Badge>}
                        {d.plateValid === false && <Badge variant="warning">Invalid plate</Badge>}
                        {d.status && <StatusBadge value={d.status} dot={false} />}
                      </div>
                    )}
                  </motion.li>
                )
              })}
            </AnimatePresence>
          </ul>
        )}
      </CardContent>
    </Card>
  )
}

function UploadAnpr({ cameras }) {
  const inputRef = useRef(null)
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState(null)
  const [cam, setCam] = useState('')
  const [result, setResult] = useState(null)
  const upload = useUploadDetection({ onSuccess: (d) => setResult(d) })

  useEffect(() => {
    if (!file) return setPreview(null)
    const url = URL.createObjectURL(file)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [file])

  const pick = (f) => {
    if (!f) return
    if (!f.type.startsWith('image/')) return toast.error('Please choose an image file')
    if (f.size > 10 * 1024 * 1024) return toast.error('Image must be under 10 MB')
    setFile(f)
    setResult(null)
  }

  const camOptions = cameras.map((c) => ({ value: c.code, label: `${c.code} · ${c.name}` }))
  const txn = result?.transaction
  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="flex items-center gap-2">
          <ImageUp className="h-4 w-4 text-primary" /> Upload image for ANPR
        </CardTitle>
        <CardDescription>Runs the AI module on a still image and passes it through the toll pipeline.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <div
          role="button"
          tabIndex={0}
          onClick={() => inputRef.current?.click()}
          onKeyDown={(e) => e.key === 'Enter' && inputRef.current?.click()}
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault()
            pick(e.dataTransfer.files?.[0])
          }}
          className="flex min-h-[120px] cursor-pointer flex-col items-center justify-center gap-2 overflow-hidden rounded-md border border-dashed bg-muted/20 p-3 text-center text-xs text-muted-foreground transition-colors hover:border-primary/50"
        >
          {preview ? (
            <img src={preview} alt="Selected" className="max-h-40 rounded object-contain" />
          ) : (
            <>
              <Upload className="h-6 w-6" />
              <span>Drop a vehicle photo here or click to browse</span>
            </>
          )}
          <input ref={inputRef} type="file" accept="image/*" hidden onChange={(e) => pick(e.target.files?.[0])} />
        </div>
        <div className="flex gap-2">
          <SimpleSelect value={cam} onChange={setCam} options={camOptions} placeholder="Camera" className="flex-1" />
          <Button disabled={!file} loading={upload.isPending} onClick={() => upload.mutate({ file, camera_code: cam || cameras[0]?.code })}>
            {!upload.isPending && <ScanLine />} Detect
          </Button>
        </div>
        {result && (
          <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="space-y-2 rounded-md border bg-muted/20 p-3 text-sm">
            <div className="flex items-center justify-between">
              <PlateTag value={result.normalized_plate} />
              <Badge variant={result.plate_valid ? 'success' : 'warning'}>{result.plate_valid ? 'Valid plate' : 'Invalid plate'}</Badge>
            </div>
            {result.message && <p className="text-xs text-muted-foreground">{result.message}</p>}
            {txn && (
              <div className="grid grid-cols-2 gap-1 text-xs">
                <span className="text-muted-foreground">Transaction</span>
                <span className="text-right font-mono">{txn.txn_id}</span>
                <span className="text-muted-foreground">Class</span>
                <span className="text-right">{txn.vehicle_type_code}</span>
                <span className="text-muted-foreground">Amount</span>
                <span className="text-right font-mono font-semibold">{formatINR(txn.total_amount)}</span>
                <span className="text-muted-foreground">Status</span>
                <span className="text-right">
                  <StatusBadge value={txn.status} />
                </span>
              </div>
            )}
            {result.violations?.length > 0 && (
              <div className="flex flex-wrap gap-1">
                {result.violations.map((v) => (
                  <Badge key={v.id || v.violation_id} variant="destructive">
                    {v.type?.replace('_', ' ')} · {formatINR(v.fine_amount)}
                  </Badge>
                ))}
              </div>
            )}
          </motion.div>
        )}
      </CardContent>
    </Card>
  )
}

export default function LiveCamera() {
  const cameras = useCameras()
  const settings = useSettings()
  const feed = useLiveDetections(20)
  const list = useMemo(() => cameras.data || [], [cameras.data])
  const [selectedId, setSelectedId] = useState(null)
  const selected = list.find((c) => c.id === selectedId) || list.find((c) => c.status === 'ONLINE') || list[0]
  const limit = Number(settings.data?.SPEED_LIMIT_KMPH) || DEFAULT_SPEED_LIMIT
  const detections = (feed.data || []).map(det)
  const camDetections = selected ? detections.filter((d) => !d.camera || d.camera === selected.code) : detections
  const online = list.filter((c) => c.status === 'ONLINE').length

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Video}
        title="Live camera monitoring"
        description={`${online} of ${list.length} cameras online · ANPR + speed detection`}
        actions={<SimulateButton cameraCode={selected?.code} />}
      />

      {cameras.error ? (
        <ErrorState error={cameras.error} onRetry={cameras.refetch} />
      ) : (
        <Stagger className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {(cameras.isLoading ? [0, 1, 2, 3] : list).map((c, i) =>
            cameras.isLoading ? (
              <Skeleton key={i} className="h-24" />
            ) : (
              <StaggerItem key={c.id}>
                <button
                  onClick={() => setSelectedId(c.id)}
                  className={cn(
                    'w-full rounded-lg border bg-card p-3 text-left transition-all hover:border-primary/50',
                    selected?.id === c.id && 'border-primary ring-1 ring-primary/40',
                  )}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2">
                      {c.status === 'ONLINE' ? <Wifi className="h-4 w-4 text-success" /> : <WifiOff className="h-4 w-4 text-destructive" />}
                      <span className="font-mono text-xs font-semibold">{c.code}</span>
                    </div>
                    <StatusBadge value={c.status} />
                  </div>
                  <p className="mt-2 truncate text-sm font-medium">{c.name}</p>
                  <p className="mt-0.5 flex gap-2 font-mono text-[11px] text-muted-foreground">
                    <span>{c.fps ?? 0} FPS</span>·<span>{c.resolution || '—'}</span>
                  </p>
                </button>
              </StaggerItem>
            ),
          )}
          {!cameras.isLoading && !list.length && (
            <div className="col-span-full">
              <EmptyState icon={Camera} title="No cameras configured" />
            </div>
          )}
        </Stagger>
      )}

      <div className="grid gap-4 xl:grid-cols-[1fr_360px]">
        <div className="space-y-4">
          <CameraView camera={selected} />
          <div className="grid gap-4 lg:grid-cols-2">
            <SpeedPanel detections={camDetections} limit={limit} />
            <UploadAnpr cameras={list} />
          </div>
        </div>
        <DetectionFeed query={feed} limit={limit} />
      </div>
    </div>
  )
}
