// Text input + textarea primitives with consistent focus ring and error state.
import { forwardRef } from 'react'
import { cn } from '@/lib/utils'

const base =
  'flex w-full rounded-md border border-input bg-background/50 px-3 py-1 text-sm shadow-sm transition-colors placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50'

export const Input = forwardRef(function Input({ className, type = 'text', invalid, ...props }, ref) {
  return (
    <input
      type={type}
      ref={ref}
      aria-invalid={invalid || undefined}
      className={cn(base, 'h-9 file:border-0 file:bg-transparent file:text-sm file:font-medium', invalid && 'border-destructive focus-visible:ring-destructive', className)}
      {...props}
    />
  )
})

export const Textarea = forwardRef(function Textarea({ className, invalid, ...props }, ref) {
  return <textarea ref={ref} className={cn(base, 'min-h-[80px] py-2', invalid && 'border-destructive', className)} {...props} />
})
