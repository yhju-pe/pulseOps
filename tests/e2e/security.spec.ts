import { existsSync, mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { expect, test, type ElectronApplication, type Page } from '@playwright/test'
import { launchApp, ROOT } from './app'
import { freePort } from './fixture'

let app: ElectronApplication
let page: Page

test.beforeAll(async () => {
  // A private database, prefix and CA port: never touch the user's data.
  const directory = mkdtempSync(path.join(tmpdir(), 'pulseops-e2e-'))
  const port = String(await freePort())
  app = await launchApp({
    PULSEOPS_USER_DATA: path.join(directory, 'user-data'),
    PULSEOPS_DB: path.join(directory, 'pulseops.sqlite3'),
    PULSEOPS_PREFIX: `SEC${process.pid}:`,
    EPICS_CA_SERVER_PORT: port,
    EPICS_CAS_SERVER_PORT: port
  })
  page = await app.firstWindow()
  await page.waitForLoadState('domcontentloaded')
})

test.afterAll(async () => {
  await app.close()
})

test('ELEC-01 main, preload and renderer are built and run separately', async () => {
  for (const entry of ['main/index.js', 'preload/index.js', 'renderer/index.html']) {
    expect(existsSync(path.join(ROOT, 'out', entry))).toBe(true)
  }
  await expect(page.getByRole('heading', { name: 'PulseOps' })).toBeVisible()
  expect(page.url()).toMatch(/^file:.*out\/renderer\/index\.html$/)
})

test('ELEC-02 the renderer has no Node access and is isolated', async () => {
  const found = await page.evaluate(() => {
    const scope = window as unknown as Record<string, unknown>
    return { require: typeof scope.require, process: typeof scope.process, Buffer: typeof scope.Buffer }
  })
  expect(found).toEqual({ require: 'undefined', process: 'undefined', Buffer: 'undefined' })
  const preferences = await app.evaluate(({ BrowserWindow }) => {
    const contents = BrowserWindow.getAllWindows()[0]!.webContents as unknown as {
      getLastWebPreferences: () => Record<string, unknown>
    }
    const used = contents.getLastWebPreferences()
    return {
      contextIsolation: used.contextIsolation,
      nodeIntegration: used.nodeIntegration,
      sandbox: used.sandbox
    }
  })
  expect(preferences).toEqual({ contextIsolation: true, nodeIntegration: false, sandbox: true })
})

test('ELEC-02 navigation and new windows are blocked, inline scripts do not run', async () => {
  const opened = await page.evaluate(() => window.open('https://example.com') === null)
  expect(opened).toBe(true)
  const injected = await page.evaluate(() => {
    const script = document.createElement('script')
    script.textContent = 'window.__injected = true'
    document.body.appendChild(script)
    return (window as unknown as Record<string, unknown>).__injected === true
  })
  expect(injected).toBe(false)
  await page.evaluate(() => {
    window.location.href = 'https://example.com/'
  })
  await page.waitForTimeout(500)
  expect(page.url()).toMatch(/^file:/)
})

test('ELEC-03 only the allowed members are exposed', async () => {
  const exposed = await page.evaluate(() =>
    Object.keys((window as unknown as { pulseops: object }).pulseops).sort()
  )
  expect(exposed).toEqual([
    'addTarget',
    'getSnapshot',
    'listIncidents',
    'onEvent',
    'removeTarget',
    'sendCommand',
    'updateTarget'
  ])
  const types = await page.evaluate(() => {
    const scope = window as unknown as Record<string, unknown>
    return { ipcRenderer: typeof scope.ipcRenderer, electron: typeof scope.electron }
  })
  expect(types).toEqual({ ipcRenderer: 'undefined', electron: 'undefined' })
})
