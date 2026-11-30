/**
 * Captures the real application for the documentation (docs/images).
 * Run with `npm run screenshots` (builds first). Not part of the test suite.
 * The data comes from the local test servers and every target is named [TEST].
 */
import { mkdirSync } from 'node:fs'
import path from 'node:path'
import { expect, test } from '@playwright/test'
import { ROOT } from './app'
import { freePort, System } from './fixture'

const IMAGES = path.join(ROOT, 'docs', 'images')

test('capture documentation screenshots', async () => {
  test.setTimeout(180_000)
  mkdirSync(IMAGES, { recursive: true })
  const system = await System.create()
  const { page } = system
  const shot = async (name: string) => {
    await page.screenshot({ path: path.join(IMAGES, `${name}.png`) })
    console.log(`saved docs/images/${name}.png`)
  }
  try {
    const closed = await freePort()
    await system.http('[TEST] 결제 API', '/ok', { intervalS: 0.5 })
    await system.tcp('[TEST] 데이터베이스 포트', system.targets.tcpPort, { intervalS: 0.5 })
    await system.http('[TEST] 검색 API (지연)', '/slow', { intervalS: 0.5 })
    await system.http('[TEST] 인증 API (오류)', '/error', { intervalS: 0.5 })
    await system.tcp('[TEST] 캐시 서버 (재시도)', closed, {
      intervalS: 60,
      timeoutS: 1,
      failureThreshold: 5
    })
    await system.http('[TEST] 배치 서버', '/ok', { intervalS: 1 })
    await (await system.detail('[TEST] 배치 서버'))
      .getByRole('button', { name: '일시 중지' })
      .click()
    await expect(system.status('[TEST] 인증 API (오류)')).toHaveText('장애')
    await page.waitForTimeout(12000)

    await system.detail('[TEST] 결제 API')
    await shot('dashboard')
    await system.detail('[TEST] 인증 API (오류)')
    await shot('incident')

    await page.getByRole('button', { name: '대상 추가' }).click()
    await expect(page.getByRole('dialog')).toBeVisible()
    await shot('add-target')
    await page.getByRole('button', { name: '취소' }).click()

    const pid = system.backendPid('ioc')
    system.suspend(pid, true)
    try {
      await expect(page.locator('[data-field="comm"]')).toHaveText('데이터 정체', {
        timeout: 10000
      })
      await system.detail('[TEST] 결제 API')
      await shot('stale')
    } finally {
      system.suspend(pid, false)
    }

    // The smallest window the app allows.
    await system.app.evaluate(({ BrowserWindow }) => {
      BrowserWindow.getAllWindows()[0]!.setSize(960, 600)
    })
    await expect(page.locator('[data-field="comm"]')).toHaveText('IOC 통신 정상', {
      timeout: 15000
    })
    await system.detail('[TEST] 인증 API (오류)')
    await shot('minimum-size')
    if (system.errors.length > 0) {
      throw new Error(`renderer errors: ${system.errors.join('; ')}`)
    }
  } finally {
    await system.dispose()
  }
})
