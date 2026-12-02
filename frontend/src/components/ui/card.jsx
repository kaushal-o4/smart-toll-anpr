// Card container primitives: Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter.
import { forwardRef } from 'react'
import { cn } from '@/lib/utils'

export const Card = forwardRef(function Card({ className, ...p }, ref) {
  return <div ref={ref} className={cn('rounded-lg border bg-card text-card-foreground shadow-sm', className)} {...p} />
})
export const CardHeader = ({ className, ...p }) => <div className={cn('flex flex-col space-y-1 p-5 pb-3', className)} {...p} />
export const CardTitle = ({ className, ...p }) => <h3 className={cn('text-sm font-semibold leading-none tracking-tight', className)} {...p} />
export const CardDescription = ({ className, ...p }) => <p className={cn('text-xs text-muted-foreground', className)} {...p} />
export const CardContent = ({ className, ...p }) => <div className={cn('p-5 pt-0', className)} {...p} />
export const CardFooter = ({ className, ...p }) => <div className={cn('flex items-center p-5 pt-0', className)} {...p} />
