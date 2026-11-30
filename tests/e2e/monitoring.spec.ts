import { expect, test } from '@playwright/test'
import { freePort, System } from './fixture'

let system: System
let closedPort: number

const ALL = ['일시 중지', '지금 점검', '수정', '삭제']

test.describe.configure({ mode: 'serial' })

test.beforeAll(async () => {
  system = await System.create()
  closedPort = await freePort()
})

test.afterAll(async () => {
  await system.dispose()
})

test('E2E-01 a target registered in the form is monitored and shown as healthy', async () => {
  const { page } = system
  await expect(page.getByText('등록된 대상이 없습니다')).toBeVisible()
  await page.getByRole('button', { name: '대상 추가' }).click()
  const dialog = page.getByRole('dialog', { name: '대상 추가' })
  await dialog.getByLabel('이름').fill('정상 API')
  await dialog.getByLabel('URL').fill('ftp://127.0.0.1/')
  await dialog.getByRole('button', { name: '저장' }).click()
  await expect(dialog.getByRole('alert')).toContainText('http://')
  await dialog.getByLabel('URL').fill(system.targets.url('/ok'))
  await dialog.getByLabel('점검 주기 (초)').fill('0.5')
  await dialog.getByRole('button', { name: '저장' }).click()
  await expect(dialog).toBeHidden()

  await expect(system.status('정상 API')).toHaveText('정상')
  await expect(system.row('정상 API').locator('[data-field="latency"]')).toHaveText(/^[\d.]+ ms$/)
  const chart = page.getByRole('img', { name: /응답 시간 차트/ })
  const before = Number(await chart.getAttribute('data-points'))
  await expect.poll(async () => Number(await chart.getAttribute('data-points'))).toBeGreaterThan(before + 1)
  await expect(chart.locator('path.recharts-line-curve')).toBeVisible()
})

test('E2E-02 a slow response and a retry are both DEGRADED but told apart', async () => {
  await system.http('느린 API', '/slow')
  // A long interval keeps it below the threshold for the whole file.
  await system.tcp('재시도 TCP', closedPort, {
    failureThreshold: 20,
    intervalS: 30,
    timeoutS: 1
  })

  await expect(system.status('느린 API')).toHaveText('응답 지연')
  await expect(system.status('느린 API')).toHaveAttribute('data-display', 'slow')
  await expect(system.status('재시도 TCP')).toHaveText(/^재시도 중 \d+\/20$/)
  await expect(system.status('재시도 TCP')).toHaveAttribute('data-display', 'retrying')
})

test('E2E-03 an HTTP error and a refused TCP connection become DOWN with an alert', async () => {
  const alert = system.page.locator('[data-announcer="urgent"]')
  await system.http('오류 API', '/error')
  await expect(system.status('오류 API')).toHaveText('장애')
  await expect(alert).toHaveText(/오류 API: 장애/)
  await expect(alert).toHaveAttribute('role', 'alert')

  await system.tcp('닫힌 TCP', closedPort)
  await expect(system.status('닫힌 TCP')).toHaveText('장애')
  await expect(alert).toHaveText(/닫힌 TCP: 장애/)
  await expect(system.page.locator('[data-field="unacknowledged"]')).toHaveText('미확인 장애 2건')
  const panel = await system.detail('닫힌 TCP')
  await expect(panel).toContainText('connection refused')
  // no measurement: a gap in the chart, not a zero
  await expect(panel.locator('[data-field="latency"]')).toHaveCount(0)
  await expect(system.row('닫힌 TCP').locator('[data-field="latency"]')).toHaveText('—')
})

test('E2E-07 STATE-09 every state is shown with its own text and icon', async () => {
  await system.http('응답 대기', '/hang', { timeoutS: 30 })
  await (await system.detail('정상 API')).getByRole('button', { name: '일시 중지' }).click()

  const expected: [string, string, string | RegExp][] = [
    ['정상 API', 'paused', '일시 중지'],
    ['느린 API', 'slow', '응답 지연'],
    ['재시도 TCP', 'retrying', /재시도 중/],
    ['오류 API', 'down', '장애'],
    ['응답 대기', 'pending', '점검 전']
  ]
  const icons = new Set<string>()
  for (const [name, display, label] of expected) {
    await expect(system.status(name)).toHaveAttribute('data-display', display)
    await expect(system.status(name)).toHaveText(label)
    icons.add((await system.status(name).locator('svg').getAttribute('class')) || '')
  }
  expect(icons.size).toBe(expected.length)

  await (await system.detail('정상 API')).getByRole('button', { name: '재개' }).click()
  await expect(system.status('정상 API')).toHaveText('정상')
  icons.add((await system.status('정상 API').locator('svg').getAttribute('class')) || '')
  expect(icons.size).toBe(expected.length + 1)
})

test('E2E-08 STATE-09 buttons follow the state of the selected target', async () => {
  await expect.poll(() => system.enabledActions('정상 API')).toEqual(ALL)
  await expect.poll(() => system.enabledActions('느린 API')).toEqual(ALL)
  await expect.poll(() => system.enabledActions('재시도 TCP')).toEqual(ALL)
  await expect
    .poll(() => system.enabledActions('오류 API'))
    .toEqual(['일시 중지', '지금 점검', '장애 확인', '수정', '삭제'])
  await expect.poll(() => system.enabledActions('응답 대기')).toEqual(['일시 중지', '수정', '삭제'])

  const panel = await system.detail('오류 API')
  await panel.getByRole('button', { name: '장애 확인' }).click()
  await expect(panel.locator('[data-field="incident"]')).toHaveText('장애 진행 중 · 확인함')
  await expect(system.status('오류 API')).toHaveText('장애') // acknowledged, not recovered
  await expect.poll(() => system.enabledActions('오류 API')).toEqual(ALL)

  await (await system.detail('오류 API')).getByRole('button', { name: '일시 중지' }).click()
  await expect(system.status('오류 API')).toHaveText('일시 중지')
  await expect.poll(() => system.enabledActions('오류 API')).toEqual(['재개', '수정', '삭제'])
})

test('E2E-08 "check now" runs a check without waiting for the interval', async () => {
  await system.http('긴 주기', '/ok', { intervalS: 600 })
  await expect(system.status('긴 주기')).toHaveText('정상')
  const panel = await system.detail('긴 주기')
  const chart = panel.getByRole('img', { name: /응답 시간 차트/ })
  await expect(chart).toHaveAttribute('data-points', /^[12]$/)
  const before = Number(await chart.getAttribute('data-points'))
  await panel.getByRole('button', { name: '지금 점검' }).click()
  await expect(chart).toHaveAttribute('data-points', String(before + 1))
  expect(system.errors).toEqual([])
})
