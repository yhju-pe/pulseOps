import path from 'node:path'
import { _electron as electron, type ElectronApplication } from '@playwright/test'

export const ROOT = path.resolve(__dirname, '../..')

/** Starts the built application (run `npm run build` first). */
export const launchApp = async (
  extra: Record<string, string> = {}
): Promise<ElectronApplication> => {
  const env: Record<string, string> = {}
  for (const [key, value] of Object.entries(process.env)) {
    // ELECTRON_RUN_AS_NODE (set by some editors) would start Electron as plain Node.
    if (value !== undefined && key !== 'ELECTRON_RUN_AS_NODE') {
      env[key] = value
    }
  }
  return electron.launch({
    args: [ROOT],
    cwd: ROOT,
    env: { ...env, PULSEOPS_HIDDEN: '1', ...extra }
  })
}
