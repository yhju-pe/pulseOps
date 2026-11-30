import { describe, expect, it } from 'vitest'
import { noticeText } from './notify'

describe('noticeText', () => {
  it('announces outages and recoveries only', () => {
    const notice = (kind: string) => noticeText({ kind, targetName: 'API', message: 'm' })
    expect(notice('opened')).toEqual({ title: '장애 발생: API', body: 'm' })
    expect(notice('recovered')!.title).toBe('복구: API')
    for (const kind of ['acknowledged', 'paused', 'reconfigured', 'deleted']) {
      expect(notice(kind)).toBeNull()
    }
  })
})
