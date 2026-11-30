import { expect, test } from '@playwright/test'
import { System } from './fixture'

let system: System

test.describe.configure({ mode: 'serial' })

test.beforeAll(async () => {
  system = await System.create()
})

test.afterAll(async () => {
  await system.dispose()
})

/** Replaces the OS notification so the test can read what would be shown. */
const recordNotifications = () =>
  system.app.evaluate(({ Notification }) => {
    const scope = globalThis as unknown as { shown: string[] }
    scope.shown = []
    Notification.prototype.show = function (this: { title: string }) {
      scope.shown.push(this.title)
    }
  })

const notifications = () =>
  system.app.evaluate(() => (globalThis as unknown as { shown: string[] }).shown)

const incidents = () => system.page.locator('tr[data-incident="DB 포트"]')

test('E2E-09 outage, acknowledgement and recovery are recorded separately', async () => {
  await recordNotifications()
  await system.tcp('DB 포트', system.targets.tcpPort)
  await expect(system.status('DB 포트')).toHaveText('정상')
  await expect(incidents()).toHaveCount(0)

  system.targets.stop()
  await expect(system.status('DB 포트')).toHaveText('장애', { timeout: 30000 })
  await expect(incidents()).toHaveCount(1)
  await expect(incidents().locator('[data-field="acked"]')).toHaveText('미확인')
  await expect(incidents().locator('[data-field="reason"]')).toHaveText('진행 중')

  await (await system.detail('DB 포트')).getByRole('button', { name: '장애 확인' }).click()
  await expect(incidents().locator('[data-field="acked"]')).not.toHaveText('미확인')
  await expect(incidents().locator('[data-field="reason"]')).toHaveText('진행 중')
  await expect(system.status('DB 포트')).toHaveText('장애')

  await system.targets.start()
  await expect(system.status('DB 포트')).toHaveText('정상', { timeout: 30000 })
  await expect(incidents().locator('[data-field="reason"]')).toHaveText('복구')
  await expect(incidents().locator('[data-field="acked"]')).not.toHaveText('미확인')
  expect(await notifications()).toEqual(['장애 발생: DB 포트', '복구: DB 포트'])
})

test('E2E-09 pausing during an outage ends it without calling it a recovery', async () => {
  system.targets.stop()
  await expect(system.status('DB 포트')).toHaveText('장애', { timeout: 30000 })
  await (await system.detail('DB 포트')).getByRole('button', { name: '일시 중지' }).click()
  await expect(system.status('DB 포트')).toHaveText('일시 중지')
  await expect(incidents()).toHaveCount(2)
  await expect(incidents().first().locator('[data-field="reason"]')).toHaveText(
    '모니터링 중지로 종료'
  )
  await expect(incidents().first().locator('[data-field="acked"]')).toHaveText('미확인')
  expect(await notifications()).toEqual([
    '장애 발생: DB 포트',
    '복구: DB 포트',
    '장애 발생: DB 포트'
  ])
  await system.targets.start()
})

test('E2E-09 targets, the paused setting and the history survive an app restart', async () => {
  await system.app.close()
  await system.open()
  await expect(system.status('DB 포트')).toHaveText('일시 중지')
  await expect(incidents()).toHaveCount(2)
  await expect(incidents().locator('[data-field="reason"]')).toHaveText([
    '모니터링 중지로 종료',
    '복구'
  ])
})

test('E2E-09 editing and deleting in the screen keep the history', async () => {
  const { page } = system
  await (await system.detail('DB 포트')).getByRole('button', { name: '수정' }).click()
  const form = page.getByRole('dialog', { name: '대상 수정' })
  await expect(form.getByLabel('포트', { exact: true })).toHaveValue(String(system.targets.tcpPort))
  await form.getByLabel('이름').fill('DB 포트 (변경)')
  await form.getByRole('button', { name: '저장' }).click()
  await expect(system.row('DB 포트 (변경)')).toBeVisible()

  await (await system.detail('DB 포트 (변경)')).getByRole('button', { name: '삭제' }).click()
  const confirm = page.getByRole('dialog', { name: '대상 삭제' })
  await confirm.getByRole('button', { name: '취소' }).click()
  await expect(system.row('DB 포트 (변경)')).toBeVisible()
  await (await system.detail('DB 포트 (변경)')).getByRole('button', { name: '삭제' }).click()
  await confirm.getByRole('button', { name: '삭제' }).click()
  await expect(page.getByText('등록된 대상이 없습니다')).toBeVisible()
  await expect(incidents()).toHaveCount(2)
  expect(system.errors).toEqual([])
})
