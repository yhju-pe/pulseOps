import { describe, expect, it } from 'vitest'
import { isCommand, isTargetId, parseTargetInput } from './validate'

const valid = {
  name: ' API ',
  kind: 'http',
  url: 'https://example.com/health',
  host: 'ignored',
  port: 9,
  intervalS: 5,
  timeoutS: 3,
  degradedMs: 500,
  failureThreshold: 3
}

describe('parseTargetInput', () => {
  it('cleans valid input', () => {
    const result = parseTargetInput(valid)
    expect(result).toEqual({
      ok: true,
      value: { ...valid, name: 'API', host: '', port: 0 }
    })
  })

  it.each([
    null,
    'text',
    [],
    { ...valid, extra: 1 },
    { ...valid, name: '' },
    { ...valid, kind: 'ping' },
    { ...valid, url: 'file:///etc/passwd' },
    { ...valid, url: 'http://user:pw@example.com' },
    { ...valid, kind: 'tcp', host: '', port: 80 },
    { ...valid, kind: 'tcp', host: 'a b', port: 80 },
    { ...valid, kind: 'tcp', host: 'localhost', port: 1.5 },
    { ...valid, intervalS: 0 },
    { ...valid, timeoutS: '3' },
    { ...valid, degradedMs: Number.NaN },
    { ...valid, failureThreshold: 100 }
  ])('rejects %j', (input) => {
    expect(parseTargetInput(input).ok).toBe(false)
  })
})

describe('ids and commands', () => {
  it('accepts only known shapes', () => {
    expect(isTargetId('a1_b-2')).toBe(true)
    expect(isTargetId('a:b')).toBe(false)
    expect(isTargetId(1)).toBe(false)
    expect(isCommand('ack')).toBe(true)
    expect(isCommand('delete')).toBe(false)
  })
})
