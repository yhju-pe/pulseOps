/**
 * What the screen shows for one target, derived from the service state and the
 * communication state (docs/PROJECT.md). Pure, so the rules are unit tested.
 */
import type { CommState, ServiceState, TargetConfig, TargetRuntime } from './types'

export type Display =
  | 'up'
  | 'slow'
  | 'retrying'
  | 'down'
  | 'paused'
  | 'pending'
  | 'stale'
  | 'disconnected'

export const DISPLAY_LABELS: Record<Display, string> = {
  up: '정상',
  slow: '응답 지연',
  retrying: '재시도 중',
  down: '장애',
  paused: '일시 중지',
  pending: '점검 전',
  stale: '데이터 정체',
  disconnected: '통신 끊김'
}

export interface Actions {
  pause: boolean
  resume: boolean
  check: boolean
  ack: boolean
  edit: boolean
  remove: boolean
}

export interface TargetView {
  display: Display
  /** The five service states. UNKNOWN whenever the data is not current. */
  status: ServiceState
  /** Display name including the reason, for example "재시도 중 1/3". */
  label: string
  /** True: values shown for this target are old. */
  outdated: boolean
  actions: Actions
}

/** Longest silence of a healthy target: one interval, one timeout and a margin. */
export const SAMPLE_MARGIN_S = 5

const NONE: Actions = {
  pause: false,
  resume: false,
  check: false,
  ack: false,
  edit: false,
  remove: false
}

const liveDisplay = (
  target: TargetConfig,
  runtime: TargetRuntime | undefined,
  now: number
): Display => {
  if (!runtime || !runtime.sample) {
    return 'pending'
  }
  const { sample } = runtime
  if (sample.state === 'PAUSED') {
    return 'paused'
  }
  const silence = target.intervalS + target.timeoutS + SAMPLE_MARGIN_S
  if (now - sample.receivedAt > silence) {
    return 'stale'
  }
  if (sample.state === 'UP') {
    return 'up'
  }
  if (sample.state === 'DOWN') {
    return 'down'
  }
  if (sample.state === 'DEGRADED') {
    return sample.fails > 0 ? 'retrying' : 'slow'
  }
  return 'pending'
}

const STATUS_OF: Record<Display, ServiceState> = {
  up: 'UP',
  slow: 'DEGRADED',
  retrying: 'DEGRADED',
  down: 'DOWN',
  paused: 'PAUSED',
  pending: 'UNKNOWN',
  stale: 'UNKNOWN',
  disconnected: 'UNKNOWN'
}

export const deriveView = (
  target: TargetConfig,
  runtime: TargetRuntime | undefined,
  comm: CommState,
  iocReady: boolean,
  now: number
): TargetView => {
  if (comm !== 'CONNECTED') {
    const display = comm === 'STALE' ? 'stale' : 'disconnected'
    return {
      display,
      status: 'UNKNOWN',
      label: DISPLAY_LABELS[display],
      outdated: true,
      actions: NONE
    }
  }
  const display = liveDisplay(target, runtime, now)
  let label = DISPLAY_LABELS[display]
  if (display === 'retrying' && runtime && runtime.sample) {
    label = `${label} ${runtime.sample.fails}/${target.failureThreshold}`
  }
  const running = display !== 'paused'
  const incident = runtime ? runtime.incident : 'NONE'
  return {
    display,
    status: STATUS_OF[display],
    label,
    outdated: display === 'stale',
    actions: {
      pause: running,
      resume: !running,
      check: running && display !== 'pending',
      ack: display === 'down' && incident === 'OPEN',
      edit: iocReady,
      remove: iocReady
    }
  }
}
