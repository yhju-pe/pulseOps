import { describe, expect, it } from 'vitest'
import { HISTORY_LIMIT, initialState, reduce } from './state'
import type { AppState, Sample, TargetConfig } from './types'

const sample = (timestamp: number, extra: Partial<Sample> = {}): Sample => ({
  targetId: 'a',
  state: 'UP',
  latencyMs: 10,
  fails: 0,
  message: 'connected',
  timestamp,
  receivedAt: timestamp,
  ...extra
})

const connected = (): AppState =>
  reduce(initialState(), { type: 'comm', state: 'CONNECTED', at: 1 })

const target = (id: string): TargetConfig => ({
  id,
  name: id,
  kind: 'tcp',
  url: '',
  host: '127.0.0.1',
  port: 1,
  intervalS: 5,
  timeoutS: 3,
  degradedMs: 100,
  failureThreshold: 3,
  enabled: true
})

describe('reduce', () => {
  it('stores samples and their chart history', () => {
    const state = reduce(connected(), { type: 'sample', sample: sample(2) })
    expect(state.runtime.a!.sample!.latencyMs).toBe(10)
    expect(state.runtime.a!.history).toEqual([{ time: 2, latencyMs: 10 }])
  })

  it('ignores a repeated or older sample', () => {
    const first = reduce(connected(), { type: 'sample', sample: sample(5) })
    const again = reduce(first, {
      type: 'sample',
      sample: sample(5, { receivedAt: 99 })
    })
    expect(again).toBe(first)
    expect(reduce(first, { type: 'sample', sample: sample(4) })).toBe(first)
  })

  it('keeps the last values on communication loss and breaks the chart line', () => {
    const before = reduce(connected(), { type: 'sample', sample: sample(2) })
    const after = reduce(before, { type: 'comm', state: 'STALE', at: 6 })
    expect(after.runtime.a!.sample).toBe(before.runtime.a!.sample)
    expect(after.runtime.a!.history.at(-1)).toEqual({ time: 6, latencyMs: null })
    // STALE -> DISCONNECTED adds no second gap
    const gone = reduce(after, { type: 'comm', state: 'DISCONNECTED', at: 9 })
    expect(gone.runtime.a!.history).toHaveLength(2)
  })

  it('limits the history length', () => {
    let state = connected()
    for (let time = 1; time <= HISTORY_LIMIT + 20; time += 1) {
      state = reduce(state, { type: 'sample', sample: sample(time) })
    }
    expect(state.runtime.a!.history).toHaveLength(HISTORY_LIMIT)
    expect(state.runtime.a!.history[0]!.time).toBe(21)
  })

  it('forgets deleted targets but keeps data that arrived early', () => {
    let state = reduce(connected(), { type: 'targets', targets: [target('a')] })
    state = reduce(state, { type: 'sample', sample: sample(2) })
    state = reduce(state, { type: 'sample', sample: sample(2, { targetId: 'new' }) })
    state = reduce(state, { type: 'targets', targets: [target('new')] })
    expect(Object.keys(state.runtime)).toEqual(['new'])
  })

  it('tracks the incident separately from the sample', () => {
    let state = reduce(connected(), {
      type: 'sample',
      sample: sample(2, { state: 'DOWN' })
    })
    state = reduce(state, { type: 'incidentState', targetId: 'a', incident: 'ACKED' })
    expect(state.runtime.a!.sample!.state).toBe('DOWN')
    expect(state.runtime.a!.incident).toBe('ACKED')
  })
})
