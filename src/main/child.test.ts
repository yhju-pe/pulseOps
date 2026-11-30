import { afterEach, describe, expect, it } from 'vitest'
import type { ProcessState } from '../shared/types'
import { ManagedChild, type Message } from './child'

// A real child process (Node) that behaves like the Python side.
const ECHO = `
const lines = require('node:readline').createInterface({ input: process.stdin })
const send = (m) => process.stdout.write(JSON.stringify(m) + '\\n')
process.stdout.write('not json\\n')
send({ type: 'ready' })
lines.on('line', (line) => {
  const request = JSON.parse(line)
  if (request.method === 'crash') process.exit(3)
  send({ type: 'response', id: request.id, ok: true, result: request.method })
})
lines.on('close', () => process.exit(0))
`

let running: ManagedChild | null = null

afterEach(async () => {
  if (running) {
    await running.stop()
  }
})

const start = (command = process.execPath) => {
  const messages: Message[] = []
  const states: ProcessState[] = []
  const logs: string[] = []
  const child = new ManagedChild({
    command,
    args: ['-e', ECHO],
    cwd: process.cwd(),
    restartDelayMs: 20,
    onMessage: (message) => {
      messages.push(message)
      if (message.type === 'ready') {
        child.markReady()
      }
    },
    onState: (state) => states.push(state),
    onLog: (text) => logs.push(text)
  })
  running = child
  child.start()
  return { child, messages, states, logs }
}

const until = async (condition: () => boolean): Promise<void> => {
  await expect.poll(condition, { timeout: 10000 }).toBe(true)
}

describe('ManagedChild', () => {
  it('matches responses to requests and ignores non-JSON output', async () => {
    const { child, messages, logs, states } = start()
    await until(() => states.includes('ready'))
    const [first, second] = await Promise.all([
      child.request({ method: 'one' }),
      child.request({ method: 'two' })
    ])
    expect([first.result, second.result]).toEqual(['one', 'two'])
    expect(messages).toEqual([{ type: 'ready' }])
    expect(logs.join('')).toContain('ignored output: not json')
  })

  it('answers pending requests and restarts after a crash', async () => {
    const { child, states, messages } = start()
    await until(() => states.includes('ready'))
    const response = await child.request({ method: 'crash' })
    expect(response.ok).toBe(false)
    await until(() => messages.length === 2)
    expect(states).toEqual(['starting', 'ready', 'stopped', 'starting', 'ready'])
  })

  it('stops by closing stdin and does not restart', async () => {
    const { child, states } = start()
    await until(() => states.includes('ready'))
    await child.stop()
    await new Promise((resolve) => setTimeout(resolve, 100))
    expect(states.at(-1)).toBe('stopped')
    expect((await child.request({ method: 'late' })).ok).toBe(false)
  })

  it('reports a command that cannot be started and keeps trying', async () => {
    const { states, logs } = start('definitely-not-a-program')
    await until(() => states.filter((state) => state === 'stopped').length >= 2)
    expect(logs.join('')).toContain('restarting in 40 ms')
  })
})
