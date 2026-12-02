// "Simulate traffic" button: POST /detections/simulate to push N synthetic vehicles through the
// full toll pipeline (demo without a real camera). Split button lets the user choose the count.
import { ChevronDown, Zap } from 'lucide-react'
import { useSimulate } from '@/api/cameras'
import { Button } from '@/components/ui/button'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'

export function SimulateButton({ cameraCode, size = 'default' }) {
  const sim = useSimulate()
  const run = (count) => sim.mutate(cameraCode ? { count, camera_code: cameraCode } : { count })
  return (
    <div className="inline-flex">
      <Button size={size} onClick={() => run(5)} loading={sim.isPending} className="rounded-r-none">
        {!sim.isPending && <Zap />} Simulate traffic
      </Button>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button size={size} className="rounded-l-none border-l border-primary-foreground/20 px-2" aria-label="Choose number of vehicles" disabled={sim.isPending}>
            <ChevronDown />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent>
          <DropdownMenuLabel className="text-xs text-muted-foreground">Vehicles to simulate</DropdownMenuLabel>
          {[1, 5, 10, 20].map((n) => (
            <DropdownMenuItem key={n} onSelect={() => run(n)}>
              {n} vehicle{n > 1 ? 's' : ''}
            </DropdownMenuItem>
          ))}
        </DropdownMenuContent>
      </DropdownMenu>
    </div>
  )
}
