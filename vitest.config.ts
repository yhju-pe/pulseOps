import { defineConfig } from 'vitest/config'

export default defineConfig({
  // Unit tests only. Playwright owns tests/e2e.
  test: { include: ['src/**/*.test.ts'], environment: 'node' }
})
