/**
 * A child process speaking one JSON object per line on stdin/stdout. It is
 * restarted with a growing delay when it dies, and asked to exit by closing its
 * stdin.
 */
import { spawn, type ChildProcessByStdio } from 'node:child_process'
import { createInterface } from 'node:readline'
import type { Readable, Writable } from 'node:stream'
import type { ProcessState } from '../shared/types'

export type Message = Record<string, unknown>

export interface ChildOptions {
  command: string
  args: string[]
  cwd: string
  restartDelayMs: number
  onMessage: (message: Message) => void
  onState: (state: ProcessState) => void
  /** stderr of the child (logs) and reasons it could not start. */
  onLog: (text: string) => void
}

type Child = ChildProcessByStdio<Writable, Readable, Readable>

const MAX_DELAY_MS = 30000
const EXIT_WAIT_MS = 3000
const REQUEST_TIMEOUT_MS = 10000

export class ManagedChild {
  private child: Child | null = null
  private stopping = false
  private failures = 0
  private timer: NodeJS.Timeout | null = null
  private nextId = 0
  private pending = new Map<number, (response: Message) => void>()

  constructor(private readonly options: ChildOptions) {}

  start = (): void => {
    this.stopping = false
    this.options.onState('starting')
    const child = spawn(this.options.command, this.options.args, {
      cwd: this.options.cwd,
      stdio: ['pipe', 'pipe', 'pipe'],
      windowsHide: true
    })
    this.child = child
    let ended = false
    const end = (reason: string): void => {
      if (ended) {
        return
      }
      ended = true
      this.handleExit(reason)
    }
    createInterface({ input: child.stdout }).on('line', (line) => {
      // Lines still buffered after the exit describe a process that is gone.
      if (this.child === child) {
        this.handleLine(line)
      }
    })
    child.stderr.setEncoding('utf8')
    child.stderr.on('data', this.options.onLog)
    // Writing to a process that just died must not crash the app.
    child.stdin.on('error', () => undefined)
    child.on('error', (error) => end(error.message))
    child.on('exit', (code) => end(`exited with code ${code}`))
  }

  /** Called by the owner once the child reported that it works. */
  markReady = (): void => {
    this.failures = 0
    this.options.onState('ready')
  }

  /** Sends a request and resolves with the child's response. */
  request = (body: Message): Promise<Message> =>
    new Promise((resolve) => {
      const child = this.child
      if (child === null || !child.stdin.writable) {
        resolve({ ok: false, error: '백엔드 프로세스가 실행 중이 아닙니다.' })
        return
      }
      this.nextId += 1
      const id = this.nextId
      const timeout = setTimeout(() => {
        this.pending.delete(id)
        resolve({ ok: false, error: '백엔드가 응답하지 않습니다.' })
      }, REQUEST_TIMEOUT_MS)
      this.pending.set(id, (response) => {
        clearTimeout(timeout)
        resolve(response)
      })
      child.stdin.write(`${JSON.stringify({ ...body, id })}\n`)
    })

  stop = (): Promise<void> => {
    this.stopping = true
    if (this.timer !== null) {
      clearTimeout(this.timer)
      this.timer = null
    }
    const child = this.child
    if (child === null) {
      return Promise.resolve()
    }
    return new Promise((resolve) => {
      const force = setTimeout(() => child.kill(), EXIT_WAIT_MS)
      child.once('exit', () => {
        clearTimeout(force)
        resolve()
      })
      child.stdin.end()
    })
  }

  private handleLine = (line: string): void => {
    let message: unknown
    try {
      message = JSON.parse(line)
    } catch {
      this.options.onLog(`ignored output: ${line}\n`)
      return
    }
    if (typeof message !== 'object' || message === null || Array.isArray(message)) {
      return
    }
    const record = message as Message
    if (record.type === 'response' && typeof record.id === 'number') {
      const resolve = this.pending.get(record.id)
      if (resolve) {
        this.pending.delete(record.id)
        resolve(record)
      }
      return
    }
    this.options.onMessage(record)
  }

  private handleExit = (reason: string): void => {
    this.child = null
    for (const resolve of this.pending.values()) {
      resolve({ ok: false, error: '백엔드 프로세스가 종료됐습니다.' })
    }
    this.pending.clear()
    this.options.onState('stopped')
    if (this.stopping) {
      return
    }
    const delay = Math.min(this.options.restartDelayMs * 2 ** this.failures, MAX_DELAY_MS)
    this.failures += 1
    this.options.onLog(`${reason}; restarting in ${delay} ms\n`)
    this.timer = setTimeout(this.start, delay)
  }
}
