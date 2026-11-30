import { describe, expect, it } from 'vitest'
import type { IncidentState, Sample, TargetConfig, TargetRuntime } from './types'
import { deriveView, type Actions } from './view'

const target: TargetConfig = {
  id: 'a',
  name: 'API',
  kind: 'http',
  url: 'http://127.0.0.1/',
  host: '',
  port: 0,
  intervalS: 5,
  timeoutS: 3,
  degradedMs: 500,
  failureThreshold: 3,
  enabled: true
}

const runtime = (
  extra: Partial<Sample>,
  incident: IncidentState = 'NONE'
): TargetRuntime => ({
  sample: {
    targetId: 'a',
    state: 'UP',
    latencyMs: 10,
    fails: 0,
    message: '',
    timestamp: 100,
    receivedAt: 100,
    ...extra
  },
  incident,
  history: []
})

const enabled = (actions: Actions): string[] =>
  Object.entries(actions)
    .filter(([, on]) => on)
    .map(([name]) => name)

const view = (value: TargetRuntime | undefined, now = 101) =>
  deriveView(target, value, 'CONNECTED', true, now)

describe('display state', () => {
  it('tells a slow response apart from a retry (D-17)', () => {
    expect(view(runtime({ state: 'DEGRADED' })).label).toBe('응답 지연')
    const retrying = view(runtime({ state: 'DEGRADED', fails: 2 }))
    expect(retrying.label).toBe('재시도 중 2/3')
    expect(retrying.status).toBe('DEGRADED')
  })

  it('is UNKNOWN when communication is not current, whatever the service said', () => {
    for (const [comm, display] of [
      ['STALE', 'stale'],
      ['DISCONNECTED', 'disconnected']
    ] as const) {
      const result = deriveView(target, runtime({ state: 'DOWN' }), comm, true, 101)
      expect(result.status).toBe('UNKNOWN')
      expect(result.display).toBe(display)
      expect(result.outdated).toBe(true)
      expect(enabled(result.actions)).toEqual([])
    }
  })

  it('marks one silent target as stale although the IOC is alive', () => {
    expect(view(runtime({}), 100 + 13).display).toBe('up')
    expect(view(runtime({}), 100 + 13.5).display).toBe('stale')
    expect(view(runtime({ state: 'PAUSED' }), 100000).display).toBe('paused')
  })
})

describe('button rules (docs/PROJECT.md)', () => {
  const rows: [string, TargetRuntime | undefined, string[]][] = [
    ['up', runtime({}), ['pause', 'check', 'edit', 'remove']],
    ['degraded', runtime({ state: 'DEGRADED' }), ['pause', 'check', 'edit', 'remove']],
    [
      'down, not acknowledged',
      runtime({ state: 'DOWN' }, 'OPEN'),
      ['pause', 'check', 'ack', 'edit', 'remove']
    ],
    [
      'down, acknowledged',
      runtime({ state: 'DOWN' }, 'ACKED'),
      ['pause', 'check', 'edit', 'remove']
    ],
    ['paused', runtime({ state: 'PAUSED' }), ['resume', 'edit', 'remove']],
    ['not checked yet', undefined, ['pause', 'edit', 'remove']],
    [
      'unknown with an open incident',
      runtime({ state: 'UNKNOWN' }, 'OPEN'),
      ['pause', 'edit', 'remove']
    ],
    [
      'degraded with an open incident',
      runtime({ state: 'DEGRADED', fails: 1 }, 'OPEN'),
      ['pause', 'check', 'edit', 'remove']
    ]
  ]

  it.each(rows)('%s', (_name, value, expected) => {
    expect(enabled(view(value).actions)).toEqual(expected)
  })

  it('disables editing while the IOC process is not ready', () => {
    const result = deriveView(target, runtime({}), 'CONNECTED', false, 101)
    expect(enabled(result.actions)).toEqual(['pause', 'check'])
  })
})
