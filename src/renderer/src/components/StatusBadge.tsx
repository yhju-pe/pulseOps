import {
  CircleCheck,
  CircleDashed,
  CirclePause,
  History,
  OctagonX,
  RotateCw,
  Timer,
  Unplug,
  type LucideIcon
} from 'lucide-react'
import type { Display } from '../../../shared/view'
import { cn } from '../lib/cn'

// A state is told by text and icon shape, not by color alone.
const STYLES: Record<Display, { icon: LucideIcon; color: string }> = {
  up: { icon: CircleCheck, color: 'text-up' },
  slow: { icon: Timer, color: 'text-slow' },
  retrying: { icon: RotateCw, color: 'text-retrying' },
  down: { icon: OctagonX, color: 'text-down' },
  paused: { icon: CirclePause, color: 'text-paused' },
  pending: { icon: CircleDashed, color: 'text-pending' },
  stale: { icon: History, color: 'text-stale' },
  disconnected: { icon: Unplug, color: 'text-disconnected' }
}

interface Props {
  display: Display
  label: string
  className?: string
}

export const StatusBadge = ({ display, label, className }: Props) => {
  const { icon: Icon, color } = STYLES[display]
  return (
    <span
      data-display={display}
      className={cn('inline-flex items-center gap-1.5 whitespace-nowrap font-medium', color, className)}
    >
      <Icon aria-hidden className="size-4 shrink-0" />
      {label}
    </span>
  )
}
