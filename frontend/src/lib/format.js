// Formatting helpers for Indian locale: ₹ currency (en-IN), numbers, and IST date/time strings.
const TZ = 'Asia/Kolkata'

const inr = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 })
const inr0 = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 })
const num = new Intl.NumberFormat('en-IN')

export const formatINR = (v, compact = false) => {
  const n = Number(v ?? 0)
  if (compact && Math.abs(n) >= 100000) return `₹${(n / 100000).toFixed(2)} L`
  return compact ? inr0.format(n) : inr.format(n)
}
export const formatNumber = (v) => num.format(Number(v ?? 0))

/** Backend timestamps may be naive (UTC); treat strings without zone as UTC. */
export function toDate(v) {
  if (!v) return null
  if (v instanceof Date) return v
  const s = String(v)
  const hasZone = /[zZ]|[+-]\d{2}:?\d{2}$/.test(s)
  const d = new Date(s.length > 10 && !hasZone ? s + 'Z' : s)
  return Number.isNaN(d.getTime()) ? null : d
}

export function formatDateTime(v) {
  const d = toDate(v)
  if (!d) return '—'
  return d.toLocaleString('en-IN', { timeZone: TZ, day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', hour12: true })
}
export function formatDate(v) {
  const d = toDate(v)
  if (!d) return '—'
  return d.toLocaleDateString('en-IN', { timeZone: TZ, day: '2-digit', month: 'short', year: 'numeric' })
}
export function formatTime(v) {
  const d = toDate(v)
  if (!d) return '—'
  return d.toLocaleTimeString('en-IN', { timeZone: TZ, hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: true })
}
/** "26 Nov" style label for chart axes. Date-only strings are used as-is (no TZ shift). */
export function shortDate(v) {
  if (!v) return ''
  const d = /^\d{4}-\d{2}-\d{2}$/.test(String(v)) ? new Date(v + 'T00:00:00') : toDate(v)
  return d ? d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short' }) : String(v)
}
export function timeAgo(v) {
  const d = toDate(v)
  if (!d) return ''
  const s = Math.round((Date.now() - d.getTime()) / 1000)
  if (s < 60) return `${Math.max(s, 0)}s ago`
  if (s < 3600) return `${Math.floor(s / 60)}m ago`
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`
  return `${Math.floor(s / 86400)}d ago`
}
/** yyyy-mm-dd for <input type="date"> in IST. */
export function isoDay(offsetDays = 0) {
  const d = new Date(Date.now() + offsetDays * 86400000)
  return d.toLocaleDateString('en-CA', { timeZone: TZ })
}
export const hourLabel = (h) => `${String(h).padStart(2, '0')}:00`
export const titleCase = (s) =>
  String(s ?? '')
    .toLowerCase()
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase())
