// Split-screen layout for Login / Forgot / Reset password: animated "gantry" brand panel + form card.
import { motion } from 'framer-motion'
import { Gauge, ScanLine, Zap } from 'lucide-react'
import { Logo } from './Logo'

const features = [
  { icon: ScanLine, title: 'ANPR at highway speed', text: 'YOLOv8 + OCR reads Indian plates without stopping the vehicle.' },
  { icon: Zap, title: 'Barrier-free tolling', text: 'FASTag / wallet deduction with GST in under a second.' },
  { icon: Gauge, title: 'Speed enforcement', text: 'Automatic e-challan when vehicles exceed the plaza limit.' },
]

export function AuthShell({ title, subtitle, children }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <div className="relative hidden overflow-hidden border-r bg-sidebar text-sidebar-foreground lg:flex lg:flex-col lg:justify-between lg:p-10">
        <div className="control-grid absolute inset-0 opacity-40" />
        <div className="absolute -left-32 top-1/3 h-96 w-96 rounded-full bg-primary/10 blur-3xl" />
        <Logo className="relative text-white" />

        <div className="relative">
          {/* stylised gantry with scanning beam */}
          <div className="relative mx-auto mb-10 h-44 max-w-md overflow-hidden rounded-xl border border-sidebar-border bg-black/30">
            <div className="absolute inset-x-6 top-5 h-2 rounded bg-primary/70" />
            <div className="absolute left-6 top-5 h-36 w-2 rounded bg-primary/50" />
            <div className="absolute right-6 top-5 h-36 w-2 rounded bg-primary/50" />
            <div className="absolute inset-x-10 top-7 h-10 animate-scan bg-gradient-to-b from-info/40 to-transparent" />
            <motion.div
              className="absolute bottom-6 flex items-center gap-2"
              initial={{ x: -140 }}
              animate={{ x: 520 }}
              transition={{ duration: 4.5, repeat: Infinity, ease: 'linear' }}
            >
              <div className="h-9 w-24 rounded-md border border-white/20 bg-white/10" />
            </motion.div>
            <div className="absolute bottom-4 inset-x-0 border-t border-dashed border-white/15" />
            <span className="plate absolute right-8 top-12 text-[10px]">MH12AB1234</span>
          </div>

          <h1 className="text-3xl font-bold leading-tight tracking-tight text-white">
            Smart barrier-free toll &<br />
            <span className="text-primary">speed enforcement</span>
          </h1>
          <p className="mt-3 max-w-md text-sm text-sidebar-foreground/70">AI-based ANPR control room for toll authorities — real-time detection, billing and violations in one console.</p>
          <div className="mt-8 grid gap-4">
            {features.map((f) => (
              <div key={f.title} className="flex gap-3">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-primary/30 bg-primary/10 text-primary">
                  <f.icon className="h-4 w-4" />
                </div>
                <div>
                  <p className="text-sm font-semibold text-white">{f.title}</p>
                  <p className="text-xs text-sidebar-foreground/60">{f.text}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
        <p className="relative text-[11px] text-sidebar-foreground/40">© {new Date().getFullYear()} TollVision · Final-year engineering project</p>
      </div>

      <div className="flex items-center justify-center p-6 sm:p-10">
        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35 }} className="w-full max-w-sm">
          <Logo className="mb-8 lg:hidden" />
          <h2 className="text-2xl font-semibold tracking-tight">{title}</h2>
          {subtitle && <p className="mt-1 text-sm text-muted-foreground">{subtitle}</p>}
          <div className="mt-8">{children}</div>
        </motion.div>
      </div>
    </div>
  )
}
