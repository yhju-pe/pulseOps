/** Messages shared by the main process, the preload script and the renderer. */

export type ServiceState = 'UNKNOWN' | 'UP' | 'DEGRADED' | 'DOWN' | 'PAUSED'
export type CommState = 'CONNECTED' | 'STALE' | 'DISCONNECTED'
export type IncidentState = 'NONE' | 'OPEN' | 'ACKED'
export type ProcessState = 'starting' | 'ready' | 'stopped'
export type CommandName = 'pause' | 'resume' | 'check' | 'ack'
export type TargetKind = 'http' | 'tcp'

export interface TargetInput {
  name: string
  kind: TargetKind
  url: string
  host: string
  port: number
  intervalS: number
  timeoutS: number
  degradedMs: number
  failureThreshold: number
}

export interface TargetConfig extends TargetInput {
  id: string
  enabled: boolean
}

export interface Sample {
  targetId: string
  state: ServiceState
  /** null: nothing was measured (failure, pause). Never plot it as 0. */
  latencyMs: number | null
  fails: number
  message: string
  /** IOC time of the check, seconds. */
  timestamp: number
  /** Time this app received it, seconds. */
  receivedAt: number
}

export interface HistoryPoint {
  time: number
  latencyMs: number | null
}

export interface TargetRuntime {
  sample: Sample | null
  incident: IncidentState
  history: HistoryPoint[]
}

export interface BackendStatus {
  ioc: ProcessState
  bridge: ProcessState
  error: string
}

export interface AppState {
  comm: { state: CommState; since: number }
  backend: BackendStatus
  targets: TargetConfig[]
  runtime: Record<string, TargetRuntime>
  /** Changes whenever the stored incident history changed. */
  incidentsRevision: number
}

export type AppEvent =
  | { type: 'comm'; state: CommState; at: number }
  | { type: 'sample'; sample: Sample }
  | { type: 'incidentState'; targetId: string; incident: IncidentState }
  | { type: 'targets'; targets: TargetConfig[] }
  | { type: 'backend'; backend: BackendStatus }
  | { type: 'incidentsChanged' }

export type CloseReason = 'recovered' | 'paused' | 'reconfigured' | 'deleted'

export interface Incident {
  id: number
  targetId: string
  targetName: string
  openedAt: number
  openMessage: string
  ackedAt: number | null
  closedAt: number | null
  closeReason: CloseReason | null
  closeMessage: string | null
}

export type Result<T = null> = { ok: true; value: T } | { ok: false; error: string }

/** Everything the renderer can do. Exposed as window.pulseops by the preload. */
export interface PulseOpsApi {
  getSnapshot: () => Promise<AppState>
  /** Returns a function that removes the listener. */
  onEvent: (listener: (event: AppEvent) => void) => () => void
  sendCommand: (targetId: string, command: CommandName) => Promise<Result>
  addTarget: (input: TargetInput) => Promise<Result<string>>
  updateTarget: (targetId: string, input: TargetInput) => Promise<Result>
  removeTarget: (targetId: string) => Promise<Result>
  listIncidents: () => Promise<Result<Incident[]>>
}

export const CHANNELS = {
  event: 'pulseops:event',
  snapshot: 'pulseops:snapshot',
  command: 'pulseops:command',
  addTarget: 'pulseops:target-add',
  updateTarget: 'pulseops:target-update',
  removeTarget: 'pulseops:target-remove',
  incidents: 'pulseops:incidents'
} as const
