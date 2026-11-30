import { describe, expect, it } from 'vitest'
import { clock, dateTime } from './format'

describe('time formats', () => {
  const seconds = new Date(2026, 0, 2, 3, 4, 5).getTime() / 1000

  it('are short and fixed width', () => {
    expect(clock(seconds)).toBe('03:04:05')
    expect(dateTime(seconds)).toBe('2026-01-02 03:04:05')
  })
})
