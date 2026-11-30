/**
 * A complete system for one test file: local target servers, the built app with
 * its two Python processes, a private database and private CA ports.
 */
import { execFileSync, spawn, type ChildProcess } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { createServer } from 'node:net'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { expect, type ElectronApplication, type Locator, type Page } from '@playwright/test'
import type { TargetInput } from '../../src/shared/types'
import { launchApp, ROOT } from './app'

const PYTHON = path.join(ROOT, 'backend', '.venv', 'Scripts', 'python.exe')

export const freePort = (): Promise<number> =>
  new Promise((resolve) => {
    const server = createServer()
    server.listen(0, '127.0.0.1', () => {
      const address = server.address()
      const port = typeof address === 'object' && address !== null ? address.port : 0
      server.close(() => resolve(port))
    })
  })

/** Local HTTP and TCP targets that can be stopped and started again. */
export class Targets {
  private child: ChildProcess | null = null

  private constructor(
    readonly httpPort: number,
    readonly tcpPort: number
  ) {}

  static create = async (): Promise<Targets> => {
    const targets = new Targets(await freePort(), await freePort())
    await targets.start()
    return targets
  }

  url = (route: string): string => `http://127.0.0.1:${this.httpPort}${route}`

  start = (): Promise<void> =>
    new Promise((resolve, reject) => {
      const child = spawn(PYTHON, [
        '-u',
        path.join(ROOT, 'tests', 'support', 'target_server.py'),
        '--http-port',
        String(this.httpPort),
        '--tcp-port',
        String(this.tcpPort)
      ])
      this.child = child
      child.stdout.once('data', () => resolve())
      child.once('exit', (code) => reject(new Error(`target server exited: ${code}`)))
    })

  stop = (): void => {
    if (this.child !== null && this.child.pid !== undefined) {
      this.child.removeAllListeners('exit')
      killTree(this.child.pid)
      this.child = null
    }
  }
}

export const killTree = (pid: number): void => {
  try {
    execFileSync('taskkill', ['/F', '/T', '/PID', String(pid)], { stdio: 'ignore' })
  } catch {
    // already gone
  }
}

export interface PythonProcess {
  pid: number
  parent: number
  command: string
}

/** Python processes of one app instance, found by its unique PV prefix. */
export const pythonProcesses = (prefix: string): PythonProcess[] => {
  const script = [
    "$ErrorActionPreference = 'Stop'",
    `@(Get-CimInstance Win32_Process -Filter "Name='python.exe'" |`,
    `  Where-Object { $_.CommandLine -like '*${prefix}*' } | ForEach-Object {`,
    '    @{ pid = $_.ProcessId; parent = $_.ParentProcessId; command = $_.CommandLine } }) |',
    '  ConvertTo-Json -Compress'
  ].join('\n')
  const output = execFileSync('powershell', ['-NoProfile', '-Command', script], {
    encoding: 'utf8'
  }).trim()
  if (output === '') {
    return []
  }
  const parsed = JSON.parse(output) as PythonProcess | PythonProcess[]
  return Array.isArray(parsed) ? parsed : [parsed]
}

export class System {
  app!: ElectronApplication
  page!: Page
  /** Page errors and console errors collected over the whole run. */
  readonly errors: string[] = []

  private constructor(
    readonly targets: Targets,
    readonly directory: string,
    readonly prefix: string,
    private readonly environment: Record<string, string>
  ) {}

  static create = async (extra: Record<string, string> = {}): Promise<System> => {
    const directory = mkdtempSync(path.join(tmpdir(), 'pulseops-e2e-'))
    const prefix = `E2E${process.pid}x${Math.floor(Math.random() * 1e6)}:`
    const serverPort = String(await freePort())
    const repeaterPort = String(await freePort())
    const system = new System(await Targets.create(), directory, prefix, {
      PULSEOPS_USER_DATA: path.join(directory, 'user-data'),
      PULSEOPS_DB: path.join(directory, 'pulseops.sqlite3'),
      PULSEOPS_PREFIX: prefix,
      EPICS_CA_SERVER_PORT: serverPort,
      EPICS_CAS_SERVER_PORT: serverPort,
      EPICS_CA_REPEATER_PORT: repeaterPort,
      EPICS_CAS_BEACON_PORT: repeaterPort,
      EPICS_CA_ADDR_LIST: '127.0.0.1',
      EPICS_CA_AUTO_ADDR_LIST: 'NO',
      EPICS_CAS_INTF_ADDR_LIST: '127.0.0.1',
      EPICS_CA_MAX_SEARCH_PERIOD: '60',
      ...extra
    })
    await system.open()
    return system
  }

  open = async (): Promise<void> => {
    this.app = await launchApp(this.environment)
    this.page = await this.app.firstWindow()
    this.page.on('pageerror', (error) => this.errors.push(error.message))
    this.page.on('console', (message) => {
      if (message.type() === 'error') {
        this.errors.push(message.text())
      }
    })
    await expect(this.page.locator('[data-field="comm"]')).toHaveText('IOC 통신 정상', {
      timeout: 30000
    })
    await expect(this.page.getByRole('button', { name: '대상 추가' })).toBeEnabled()
  }

  dispose = async (): Promise<void> => {
    await this.app.close().catch(() => undefined)
    for (const found of pythonProcesses(this.prefix)) {
      killTree(found.pid)
    }
    this.targets.stop()
    rmSync(this.directory, { recursive: true, force: true, maxRetries: 5 })
  }

  /** Registers a target through the same IPC call the form uses. */
  add = async (name: string, input: Partial<TargetInput>): Promise<string> => {
    const complete: TargetInput = {
      name,
      kind: 'http',
      url: '',
      host: '',
      port: 0,
      intervalS: 0.5,
      timeoutS: 5,
      degradedMs: 500,
      failureThreshold: 2,
      ...input
    }
    const result = await this.page.evaluate((value) => window.pulseops.addTarget(value), complete)
    if (!result.ok) {
      throw new Error(result.error)
    }
    return result.value
  }

  http = (name: string, route: string, extra: Partial<TargetInput> = {}): Promise<string> =>
    this.add(name, { kind: 'http', url: this.targets.url(route), ...extra })

  tcp = (name: string, port: number, extra: Partial<TargetInput> = {}): Promise<string> =>
    this.add(name, { kind: 'tcp', host: '127.0.0.1', port, ...extra })

  row = (name: string): Locator => this.page.locator(`tr[data-target="${name}"]`)

  status = (name: string): Locator => this.row(name).locator('[data-display]')

  /** Selects a target and returns its detail panel. */
  detail = async (name: string): Promise<Locator> => {
    await this.row(name).getByRole('button', { name }).click()
    const panel = this.page.getByRole('region', { name: `${name} 상세` })
    await expect(panel).toBeVisible()
    return panel
  }

  /** Names of the enabled buttons in the action group of the selected target. */
  enabledActions = async (name: string): Promise<string[]> => {
    const panel = await this.detail(name)
    const buttons = panel.getByRole('group', { name: '대상 조작' }).getByRole('button')
    const found: string[] = []
    for (const button of await buttons.all()) {
      if (await button.isEnabled()) {
        found.push((await button.innerText()).trim())
      }
    }
    return found
  }

  /** The python process tree root of "ioc" or "bridge". */
  backendPid = (module: 'ioc' | 'bridge'): number => {
    const found = pythonProcesses(this.prefix).filter((entry) =>
      entry.command.includes(`pulseops.${module}`)
    )
    const ids = new Set(found.map((entry) => entry.pid))
    const root = found.find((entry) => !ids.has(entry.parent))
    if (!root) {
      throw new Error(`no ${module} process`)
    }
    return root.pid
  }

  suspend = (pid: number, suspended: boolean): void => {
    const script = path.join(ROOT, 'tests', 'support', 'suspend.py')
    execFileSync(PYTHON, [script, suspended ? 'suspend' : 'resume', String(pid)])
  }
}
