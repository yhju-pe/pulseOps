/**
 * Runs the two Python processes and turns their messages into application events.
 * The IOC takes configuration requests; the bridge delivers live data and takes
 * commands.
 */
import { appendFileSync, mkdirSync } from 'node:fs'
import { join } from 'node:path'
import { initialState, reduce } from '../shared/state'
import type {
  AppEvent,
  AppState,
  CommandName,
  Incident,
  ProcessState,
  Result,
  Sample,
  TargetConfig,
  TargetInput
} from '../shared/types'
import { ManagedChild, type Message } from './child'

export interface BackendOptions {
  python: string
  backendDirectory: string
  database: string
  seed: string
  prefix: string
  logDirectory: string
  restartDelayMs: number
}

export interface IncidentNotice {
  kind: string
  targetName: string
  message: string
}

const now = (): number => Date.now() / 1000

const toResult = <T>(response: Message, value: T): Result<T> =>
  response.ok === true
    ? { ok: true, value }
    : { ok: false, error: String(response.error || '요청에 실패했습니다.') }

export class Backend {
  private state: AppState = initialState()
  private readonly ioc: ManagedChild
  private readonly bridge: ManagedChild

  constructor(
    options: BackendOptions,
    private readonly onEvent: (event: AppEvent) => void,
    private readonly onNotice: (notice: IncidentNotice) => void
  ) {
    mkdirSync(options.logDirectory, { recursive: true })
    const python = (name: 'ioc' | 'bridge', args: string[]): ManagedChild =>
      new ManagedChild({
        command: options.python,
        args: ['-u', '-m', `pulseops.${name}`, '--prefix', options.prefix, ...args],
        cwd: options.backendDirectory,
        restartDelayMs: options.restartDelayMs,
        onMessage: name === 'ioc' ? this.handleIoc : this.handleBridge,
        onState: (state) => this.setProcess(name, state),
        onLog: (text) =>
          appendFileSync(join(options.logDirectory, `${name}.log`), text)
      })
    const seed = options.seed ? ['--seed', options.seed] : []
    this.ioc = python('ioc', ['--stdio', '--db', options.database, ...seed])
    this.bridge = python('bridge', [])
  }

  start = (): void => {
    this.ioc.start()
    this.bridge.start()
  }

  stop = async (): Promise<void> => {
    await Promise.all([this.bridge.stop(), this.ioc.stop()])
  }

  snapshot = (): AppState => this.state

  command = async (targetId: string, command: CommandName): Promise<Result> =>
    toResult(await this.bridge.request({ targetId, command }), null)

  addTarget = async (target: TargetInput): Promise<Result<string>> => {
    const response = await this.ioc.request({
      method: 'targets.add',
      params: { target }
    })
    return toResult(response, String(response.result))
  }

  updateTarget = async (id: string, target: TargetInput): Promise<Result> =>
    toResult(
      await this.ioc.request({ method: 'targets.update', params: { id, target } }),
      null
    )

  removeTarget = async (id: string): Promise<Result> =>
    toResult(
      await this.ioc.request({ method: 'targets.remove', params: { id } }),
      null
    )

  listIncidents = async (): Promise<Result<Incident[]>> => {
    const response = await this.ioc.request({ method: 'incidents.list' })
    return toResult(response, (response.result || []) as Incident[])
  }

  private publish = (event: AppEvent): void => {
    this.state = reduce(this.state, event)
    this.onEvent(event)
  }

  private setProcess = (name: 'ioc' | 'bridge', state: ProcessState): void => {
    const error = state === 'ready' && name === 'ioc' ? '' : this.state.backend.error
    this.publish({
      type: 'backend',
      backend: { ...this.state.backend, [name]: state, error }
    })
    // Without the bridge nobody can report the connection any more.
    if (name === 'bridge' && state === 'stopped') {
      this.publish({ type: 'comm', state: 'DISCONNECTED', at: now() })
    }
    // A new bridge only starts delivering data once it connected.
    if (name === 'bridge' && state === 'starting') {
      this.bridgeReady = false
    }
    if (name === 'ioc' && state === 'ready') {
      this.publish({ type: 'incidentsChanged' })
    }
  }

  private bridgeReady = false

  // The Python side owns these message shapes (backend/pulseops/ioc.py, bridge.py).
  private handleIoc = (message: Message): void => {
    if (message.type === 'ready') {
      this.ioc.markReady()
    } else if (message.type === 'targets') {
      this.publish({ type: 'targets', targets: message.targets as TargetConfig[] })
    } else if (message.type === 'incident') {
      this.publish({ type: 'incidentsChanged' })
      this.onNotice(message as unknown as IncidentNotice)
    } else if (message.type === 'fatal') {
      this.publish({
        type: 'backend',
        backend: { ...this.state.backend, error: String(message.error) }
      })
    }
  }

  private handleBridge = (message: Message): void => {
    if (!this.bridgeReady) {
      this.bridgeReady = true
      this.bridge.markReady()
    }
    if (message.type === 'comm') {
      this.publish({
        type: 'comm',
        state: message.state as AppState['comm']['state'],
        at: now()
      })
    } else if (message.type === 'sample') {
      const sample = message.sample as Omit<Sample, 'receivedAt'>
      this.publish({ type: 'sample', sample: { ...sample, receivedAt: now() } })
    } else if (message.type === 'incidentState') {
      this.publish(message as unknown as AppEvent)
    }
  }
}
