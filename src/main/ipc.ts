/**
 * The only entry points from the renderer. Every handler checks who is calling
 * and validates its arguments before anything reaches Python.
 */
import { CHANNELS, type Result } from '../shared/types'
import { isCommand, isTargetId, parseTargetInput } from '../shared/validate'
import type { Backend } from './backend'

type Handler = (...args: unknown[]) => unknown

export interface Registrar {
  handle: (
    channel: string,
    listener: (event: { senderFrame: unknown }, ...args: unknown[]) => unknown
  ) => void
}

const rejected: Result = { ok: false, error: '잘못된 요청입니다.' }

export const registerIpc = (
  ipc: Registrar,
  backend: Backend,
  isTrusted: (senderFrame: unknown) => boolean
): void => {
  const handle = (channel: string, handler: Handler): void => {
    ipc.handle(channel, (event, ...args) => {
      if (!isTrusted(event.senderFrame)) {
        throw new Error('untrusted sender')
      }
      return handler(...args)
    })
  }

  handle(CHANNELS.snapshot, () => backend.snapshot())
  handle(CHANNELS.incidents, () => backend.listIncidents())
  handle(CHANNELS.command, (targetId, command) =>
    isTargetId(targetId) && isCommand(command)
      ? backend.command(targetId, command)
      : rejected
  )
  handle(CHANNELS.addTarget, (input) => {
    const parsed = parseTargetInput(input)
    return parsed.ok ? backend.addTarget(parsed.value) : parsed
  })
  handle(CHANNELS.updateTarget, (targetId, input) => {
    if (!isTargetId(targetId)) {
      return rejected
    }
    const parsed = parseTargetInput(input)
    return parsed.ok ? backend.updateTarget(targetId, parsed.value) : parsed
  })
  handle(CHANNELS.removeTarget, (targetId) =>
    isTargetId(targetId) ? backend.removeTarget(targetId) : rejected
  )
}
