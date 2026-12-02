// 404 page shown for unknown routes (inside the app shell, or standalone when signed out).
import { Link } from 'react-router-dom'
import { Home } from 'lucide-react'
import { Button } from '@/components/ui/button'

export default function NotFound({ standalone }) {
  return (
    <div className={`flex flex-col items-center justify-center gap-4 text-center ${standalone ? 'min-h-screen' : 'py-24'}`}>
      <div className="font-mono text-7xl font-bold tracking-tighter text-primary">404</div>
      <span className="plate text-sm">NO ENTRY</span>
      <h1 className="text-xl font-semibold">Lane not found</h1>
      <p className="max-w-sm text-sm text-muted-foreground">The page you are looking for does not exist or has been moved.</p>
      <Button asChild>
        <Link to="/dashboard">
          <Home /> Back to dashboard
        </Link>
      </Button>
    </div>
  )
}
