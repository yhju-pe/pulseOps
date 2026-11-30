import { expect, test } from '@playwright/test'
import { killTree, System } from './fixture'

let system: System

test.describe.configure({ mode: 'serial' })

test.beforeAll(async () => {
  // A slow restart keeps the disconnected state visible long enough to check it.
  system = await System.create({ PULSEOPS_RESTART_DELAY_MS: '8000' })
  await system.http('웹', '/ok')
  await system.tcp('포트', system.targets.tcpPort)
  await expect(system.status('웹')).toHaveText('정상')
  await expect(system.status('포트')).toHaveText('정상')
})

test.afterAll(async () => {
  await system.dispose()
})

const comm = () => system.page.locator('[data-field="comm"]')
const urgent = () => system.page.locator('[data-announcer="urgent"]')
const received = (name: string) => system.row(name).locator('[data-field="received"]')
const sequence = async () =>
  Number(await urgent().locator('span').getAttribute('data-sequence'))

/** Only a new sample changes the "last received" time. */
const expectNewData = async (name: string, old: string) => {
  await expect(received(name)).not.toHaveText(old, { timeout: 30000 })
  await expect(system.status(name)).toHaveText('정상')
}

test('E2E-05 a frozen IOC is shown as stale data, keeping the last values', async () => {
  const panel = await system.detail('웹')
  const pid = system.backendPid('ioc')
  const frozenAt = Date.now()
  let frozenValue: string
  system.suspend(pid, true)
  try {
    await expect(comm()).toHaveText('데이터 정체', { timeout: 10000 })
    // 3 s threshold + timer, measured from the freeze including the helper process
    expect(Date.now() - frozenAt).toBeLessThan(7000)
    for (const name of ['웹', '포트']) {
      await expect(system.status(name)).toHaveText('데이터 정체')
      await expect(system.row(name).locator('[data-field="latency"]')).toContainText('ms')
      await expect(system.row(name).locator('[data-field="latency"]')).toContainText('과거 값')
    }
    frozenValue = await received('웹').innerText()
    await system.page.waitForTimeout(2000)
    await expect(received('웹')).toHaveText(frozenValue)
    await expect(system.page.getByRole('button', { name: '대상 추가' })).toBeDisabled()
    await expect(panel.locator('[data-field="outdated"]')).toContainText('현재 값이 아닙니다')
    await expect(panel.locator('[data-field="outdated"]')).toContainText('UP')
    await expect(system.page.locator('[data-field="banner"]')).toContainText('현재 상태가 아닙니다')
    await expect(urgent()).toContainText('데이터 정체')
    await expect.poll(() => system.enabledActions('웹')).toEqual([])
  } finally {
    system.suspend(pid, false)
  }
  await expect(comm()).toHaveText('IOC 통신 정상', { timeout: 15000 })
  await expectNewData('웹', frozenValue)
  await expect(system.page.locator('[data-field="banner"]')).toHaveCount(0)
})

test('E2E-04 E2E-06 a dead IOC is disconnected, then restarts and data resumes', async () => {
  const panel = await system.detail('웹')
  const announced = await sequence()
  killTree(system.backendPid('ioc'))
  await expect(comm()).toHaveText('통신 끊김', { timeout: 7000 })
  for (const name of ['웹', '포트']) {
    await expect(system.status(name)).toHaveText('통신 끊김')
  }
  await expect(panel.locator('[data-field="outdated"]')).toBeVisible()
  await expect(urgent()).toContainText('통신 끊김')
  // The second communication loss of this run is announced again.
  expect(await sequence()).toBeGreaterThan(announced)
  const lost = await received('웹').innerText()
  await expect.poll(() => system.enabledActions('웹')).toEqual([])
  await expect(system.page.getByRole('button', { name: '대상 추가' })).toBeDisabled()
  // Even a direct call cannot send a command while disconnected.
  const refused = await system.page.evaluate(async () => {
    const state = await window.pulseops.getSnapshot()
    return window.pulseops.sendCommand(state.targets[0]!.id, 'pause')
  })
  expect(refused.ok).toBe(false)

  // The app restarts the IOC; the targets come back from the database.
  await expect(comm()).toHaveText('IOC 통신 정상', { timeout: 60000 })
  await expectNewData('웹', lost)
  await expect(system.status('포트')).toHaveText('정상', { timeout: 30000 })
  const chart = (await system.detail('웹')).getByRole('img', { name: /응답 시간 차트/ })
  expect(Number(await chart.getAttribute('data-gaps'))).toBeGreaterThan(0)
})

test('E2E-06 a dead bridge process is restarted and delivers data again', async () => {
  killTree(system.backendPid('bridge'))
  await expect(comm()).toHaveText('통신 끊김', { timeout: 7000 })
  const lost = await received('웹').innerText()
  await expect(comm()).toHaveText('IOC 통신 정상', { timeout: 30000 })
  await expectNewData('웹', lost)
})

test('E2E-06 a stopped target server becomes DOWN and recovers after restart', async () => {
  system.targets.stop()
  for (const name of ['웹', '포트']) {
    await expect(system.status(name)).toHaveText('장애', { timeout: 30000 })
  }
  await expect(comm()).toHaveText('IOC 통신 정상') // a service outage, not a comm fault
  await system.targets.start()
  for (const name of ['웹', '포트']) {
    await expect(system.status(name)).toHaveText('정상', { timeout: 30000 })
  }
  expect(system.errors).toEqual([])
})
