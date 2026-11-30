import { describe, expect, it, vi } from 'vitest'
import { CHANNELS } from '../shared/types'
import type { Backend } from './backend'
import { registerIpc } from './ipc'

const setup = () => {
  const handlers = new Map<string, (...args: unknown[]) => unknown>()
  const backend = {
    command: vi.fn(() => 'sent'),
    removeTarget: vi.fn(() => 'removed'),
    addTarget: vi.fn(),
    updateTarget: vi.fn()
  }
  registerIpc(
    {
      handle: (channel, listener) => {
        handlers.set(channel, (...args) => listener({ senderFrame: args[0] }, ...args.slice(1)))
      }
    },
    backend as unknown as Backend,
    (frame) => frame === 'app'
  )
  const call = (channel: string, ...args: unknown[]) => handlers.get(channel)!(...args)
  return { backend, call }
}

describe('registerIpc', () => {
  it('rejects a foreign sender before touching the backend', () => {
    const { backend, call } = setup()
    expect(() => call(CHANNELS.command, 'other', 'a1', 'pause')).toThrow('untrusted')
    expect(backend.command).not.toHaveBeenCalled()
  })

  it('forwards only validated arguments', () => {
    const { backend, call } = setup()
    expect(call(CHANNELS.command, 'app', 'a1', 'pause')).toBe('sent')
    for (const [id, command] of [['a:b', 'pause'], ['a1', 'rm'], [1, 'ack']]) {
      expect(call(CHANNELS.command, 'app', id, command)).toMatchObject({ ok: false })
    }
    expect(call(CHANNELS.removeTarget, 'app', '../x')).toMatchObject({ ok: false })
    expect(call(CHANNELS.addTarget, 'app', { name: 'x' })).toMatchObject({ ok: false })
    expect(call(CHANNELS.updateTarget, 'app', 'a1', null)).toMatchObject({ ok: false })
    expect(backend.command).toHaveBeenCalledTimes(1)
    expect(backend.removeTarget).not.toHaveBeenCalled()
    expect(backend.addTarget).not.toHaveBeenCalled()
    expect(backend.updateTarget).not.toHaveBeenCalled()
  })
})
