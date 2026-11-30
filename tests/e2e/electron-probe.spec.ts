import path from 'node:path'
import { _electron as electron, expect, test } from '@playwright/test'

const appDirectory = path.join(__dirname, 'probe-app')

const launch = async (extra: Record<string, string> = {}) => {
  const env: Record<string, string> = {}
  for (const [key, value] of Object.entries(process.env)) {
    // ELECTRON_RUN_AS_NODE (set by some editors) would start Electron as plain Node.
    if (value !== undefined && key !== 'ELECTRON_RUN_AS_NODE') {
      env[key] = value
    }
  }
  return electron.launch({
    args: [path.join(appDirectory, 'main.cjs')],
    env: { ...env, ...extra }
  })
}

const inspectRenderer = async (extra: Record<string, string> = {}) => {
  const app = await launch(extra)
  try {
    const page = await app.firstWindow()
    await page.waitForLoadState('domcontentloaded')
    const found = await page.evaluate(() => ({
      require: typeof (window as unknown as Record<string, unknown>).require,
      process: typeof (window as unknown as Record<string, unknown>).process,
      probe: Object.keys((window as unknown as Record<string, object>).probe || {})
    }))
    await expect(page.getByRole('button', { name: 'probe' })).toBeEnabled()
    const versions = await app.evaluate(() => ({
      electron: process.versions.electron,
      chrome: process.versions.chrome,
      node: process.versions.node
    }))
    return { found, versions }
  } finally {
    await app.close()
  }
}

test('Playwright drives Electron and sees an isolated renderer', async () => {
  const { found, versions } = await inspectRenderer()
  console.log(`runtime: ${JSON.stringify(versions)}`)
  expect(found).toEqual({ require: 'undefined', process: 'undefined', probe: ['ping'] })
})

test('negative control: an insecure window is detected', async () => {
  const { found } = await inspectRenderer({ PROBE_INSECURE: '1' })
  expect(found.require).toBe('function')
})
