import { expect, test } from '@playwright/test'
import { killTree, pythonProcesses, System } from './fixture'

let system: System

test.describe.configure({ mode: 'serial' })

test.beforeAll(async () => {
  system = await System.create()
  await system.http('웹', '/ok')
  await expect(system.status('웹')).toHaveText('정상')
})

test.afterAll(async () => {
  await system.dispose()
})

const modules = (): string[] =>
  pythonProcesses(system.prefix)
    .map((entry) => (entry.command.includes('pulseops.ioc') ? 'ioc' : 'bridge'))
    .sort()

test('ELEC-04 invalid IPC input is rejected before it reaches Python', async () => {
  const results = await system.page.evaluate(async () => {
    const api = window.pulseops as unknown as Record<
      string,
      (...args: unknown[]) => Promise<{ ok: boolean; error?: string }>
    >
    const good = (await window.pulseops.getSnapshot()).targets[0]!
    const { id, enabled, ...input } = good
    void enabled
    return Promise.all([
      api.sendCommand!('../x', 'pause'),
      api.sendCommand!(id, 'shutdown'),
      api.sendCommand!({ id }, 'pause'),
      api.addTarget!({ ...input, port: 'abc', intervalS: -1 }),
      api.addTarget!({ ...input, extra: true }),
      api.addTarget!({ ...input, url: 'file:///C:/Windows/win.ini' }),
      api.updateTarget!(id, 'text'),
      api.removeTarget!('a'.repeat(100))
    ])
  })
  expect(results.map((result) => result.ok)).toEqual(Array(8).fill(false))
  // Messages of the main process are Korean, Python's are English: all eight
  // were rejected before reaching Python.
  for (const result of results) {
    expect(result.error).toMatch(/[가-힣]/)
  }
  const after = await system.page.evaluate(() => window.pulseops.getSnapshot())
  expect(after.targets.map((target) => target.name)).toEqual(['웹'])
  await expect(system.status('웹')).toHaveText('정상')
})

test('ELEC-06 reloading adds no subscriptions, listeners or processes', async () => {
  const { page } = system
  const chart = page.getByRole('img', { name: /응답 시간 차트/ })
  const points = async () => Number(await chart.getAttribute('data-points'))
  await expect.poll(points).toBeGreaterThan(5)
  const collected = await points()
  const processes = () =>
    pythonProcesses(system.prefix)
      .map((entry) => entry.pid)
      .sort()
  const running = processes()

  for (let round = 0; round < 3; round += 1) {
    await page.reload()
    await expect(system.status('웹')).toHaveText('정상')
  }
  // The snapshot restores the chart history that was collected before.
  expect(await points()).toBeGreaterThanOrEqual(collected)
  expect(processes()).toEqual(running)

  // Removing a listener really removes it.
  const counts = await page.evaluate(async () => {
    const wait = () => new Promise((resolve) => setTimeout(resolve, 1500))
    let removed = 0
    let kept = 0
    for (let index = 0; index < 30; index += 1) {
      window.pulseops.onEvent(() => (removed += 1))()
    }
    const stop = window.pulseops.onEvent((event) => {
      if (event.type === 'sample') {
        kept += 1
      }
    })
    await wait()
    stop()
    const atStop = kept
    await wait()
    return { removed, atStop, later: kept }
  })
  expect(counts.removed).toBe(0)
  expect(counts.atStop).toBeGreaterThan(0)
  expect(counts.later).toBe(counts.atStop)
  expect(system.errors).toEqual([])
})

test('ELEC-05 closing the app ends both Python processes', async () => {
  expect(new Set(modules())).toEqual(new Set(['bridge', 'ioc']))
  await system.app.close()
  await expect.poll(() => modules(), { timeout: 10000 }).toEqual([])
})

test('ELEC-05 Python processes also exit when the app is killed', async () => {
  await system.open()
  expect(new Set(modules())).toEqual(new Set(['bridge', 'ioc']))
  // Playwright starts Electron through a shell, so app.process() is not the app.
  const shell = system.app.process().pid!
  const main = await system.app.evaluate(() => process.pid)
  // Only the main process: the children must notice on their own (stdin closes).
  process.kill(main)
  await expect.poll(() => modules(), { timeout: 15000 }).toEqual([])
  killTree(shell)
})
