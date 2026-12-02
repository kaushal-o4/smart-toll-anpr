// Small shared helpers: `cn` merges Tailwind classes, plus blob download and CSV export helpers.
import { clsx } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs) {
  return twMerge(clsx(inputs))
}

/** Trigger a browser download for a Blob. */
export function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

/** Convert rows to CSV using column definitions [{header, value: row => any}] and download it. */
export function exportCsv(rows, columns, filename) {
  const esc = (v) => {
    const s = v === null || v === undefined ? '' : String(v)
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
  }
  const lines = [columns.map((c) => esc(c.header)).join(',')]
  rows.forEach((r) => lines.push(columns.map((c) => esc(c.value(r))).join(',')))
  downloadBlob(new Blob(['﻿' + lines.join('\n')], { type: 'text/csv;charset=utf-8' }), filename)
}

/** Extract a readable message from an axios error (`{detail}` per the API contract). */
export function errorMessage(err, fallback = 'Something went wrong') {
  const d = err?.response?.data?.detail
  if (typeof d === 'string') return d
  if (Array.isArray(d) && d.length) return d.map((x) => x.msg || JSON.stringify(x)).join(', ')
  if (err?.code === 'ERR_NETWORK') return 'Cannot reach the server. Is the backend running?'
  return err?.message || fallback
}
