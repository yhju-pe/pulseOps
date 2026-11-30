/**
 * How events change the application state. The main process keeps the state for
 * snapshots (so a reloaded window loses nothing) and the renderer applies the
 * same events, so both use this one pure function.
 */
import type { AppEvent, AppState, HistoryPoint, TargetRuntime } from './types'

export const HISTORY_LIMIT = 150

export const initialState = (): AppState => ({
  comm: { state: 'DISCONNECTED', since: 0 },
  backend: { ioc: 'starting', bridge: 'starting', error: '' },
  targets: [],
  runtime: {},
  incidentsRevision: 0
})

export const emptyRuntime = (): TargetRuntime => ({
  sample: null,
  incident: 'NONE',
  history: []
})

const append = (history: HistoryPoint[], point: HistoryPoint): HistoryPoint[] =>
  [...history, point].slice(-HISTORY_LIMIT)

const withRuntime = (
  state: AppState,
  targetId: string,
  change: (runtime: TargetRuntime) => TargetRuntime
): AppState => {
  const current = state.runtime[targetId] || emptyRuntime()
  return { ...state, runtime: { ...state.runtime, [targetId]: change(current) } }
}

/** A gap in every chart: the time without data must not be bridged by a line. */
const interrupt = (
  runtime: Record<string, TargetRuntime>,
  time: number
): Record<string, TargetRuntime> =>
  Object.fromEntries(
    Object.entries(runtime).map(([id, value]) => [
      id,
      { ...value, history: append(value.history, { time, latencyMs: null }) }
    ])
  )

export const reduce = (state: AppState, event: AppEvent): AppState => {
  switch (event.type) {
    case 'comm': {
      if (event.state === state.comm.state) {
        return state
      }
      const lost = state.comm.state === 'CONNECTED'
      return {
        ...state,
        comm: { state: event.state, since: event.at },
        // Samples are kept: the screen shows them as the last known values.
        runtime: lost ? interrupt(state.runtime, event.at) : state.runtime
      }
    }
    case 'sample': {
      const { sample } = event
      const current = state.runtime[sample.targetId]
      // A reconnection delivers the current value again: not a new measurement.
      if (current && current.sample && current.sample.timestamp >= sample.timestamp) {
        return state
      }
      return withRuntime(state, sample.targetId, (runtime) => ({
        ...runtime,
        sample,
        history: append(runtime.history, {
          time: sample.timestamp,
          latencyMs: sample.latencyMs
        })
      }))
    }
    case 'incidentState':
      return withRuntime(state, event.targetId, (runtime) => ({
        ...runtime,
        incident: event.incident
      }))
    case 'targets': {
      const kept = new Set(event.targets.map((target) => target.id))
      const removed = state.targets.filter((target) => !kept.has(target.id))
      const runtime = { ...state.runtime }
      for (const target of removed) {
        delete runtime[target.id]
      }
      return { ...state, targets: event.targets, runtime }
    }
    case 'backend':
      return { ...state, backend: event.backend }
    case 'incidentsChanged':
      return { ...state, incidentsRevision: state.incidentsRevision + 1 }
  }
}
