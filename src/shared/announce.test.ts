import { describe, expect, it } from 'vitest'
import { announce, type Observed } from './announce'
import type { Display } from './view'

const observed = (display: Display, comm: Observed['comm'] = 'CONNECTED'): Observed => ({
  comm,
  targets: { a: { name: 'API', display } }
})

describe('announce', () => {
  it('interrupts for an outage and is polite about recovery', () => {
    expect(announce(observed('retrying'), observed('down'))).toEqual({
      urgent: ['API: 장애'],
      polite: []
    })
    expect(announce(observed('down'), observed('up')).polite).toEqual(['API: 정상'])
  })

  it('says nothing when nothing changed', () => {
    expect(announce(observed('up'), observed('up'))).toEqual({ urgent: [], polite: [] })
  })

  it('reports communication loss once instead of every target', () => {
    const lost = announce(observed('up'), observed('stale', 'STALE'))
    expect(lost.urgent).toHaveLength(1)
    expect(lost.urgent[0]).toContain('데이터 정체')
    const back = announce(observed('stale', 'STALE'), observed('up'))
    expect(back).toEqual({ urgent: [], polite: ['통신이 복구됐습니다.'] })
  })
})
