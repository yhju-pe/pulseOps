import { deriveView, type TargetView } from '../../shared/view'
import type { TargetConfig, TargetRuntime } from '../../shared/types'
import { useStore } from './store'

export const useTargetView = (
  target: TargetConfig
): { view: TargetView; runtime: TargetRuntime | undefined } => {
  // Each selector reads one value, so another target's samples cause no render.
  const runtime = useStore((store) => store.app.runtime[target.id])
  const comm = useStore((store) => store.app.comm.state)
  const iocReady = useStore((store) => store.app.backend.ioc === 'ready')
  const now = useStore((store) => store.now)
  return { view: deriveView(target, runtime, comm, iocReady, now), runtime }
}
