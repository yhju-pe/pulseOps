/// <reference types="vite/client" />
import type { PulseOpsApi } from '../../shared/types'

declare global {
  interface Window {
    pulseops: PulseOpsApi
  }
}
