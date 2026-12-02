// Image from backend /media with a graceful placeholder when missing or failing to load.
import { useState } from 'react'
import { ImageOff } from 'lucide-react'
import { mediaUrl } from '@/api/client'
import { cn } from '@/lib/utils'

export function EvidenceImage({ src, alt = 'Evidence', className }) {
  const [failed, setFailed] = useState(false)
  const url = mediaUrl(src)
  if (!url || failed) {
    return (
      <div className={cn('flex flex-col items-center justify-center gap-1 rounded-md border border-dashed bg-muted/40 text-xs text-muted-foreground', className)}>
        <ImageOff className="h-5 w-5" />
        No image
      </div>
    )
  }
  return <img src={url} alt={alt} onError={() => setFailed(true)} className={cn('rounded-md border object-cover', className)} loading="lazy" />
}
