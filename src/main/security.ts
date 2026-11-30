import type { WebPreferences } from 'electron'

export const secureWebPreferences = (preload: string): WebPreferences => ({
  preload,
  contextIsolation: true,
  nodeIntegration: false,
  sandbox: true
})

/**
 * True only for our own page: the dev server origin in development, otherwise the
 * built index.html. Used for navigation and for checking who sends IPC messages.
 */
export const isAppUrl = (url: string, appUrl: string): boolean => {
  const target = URL.parse(url)
  const own = URL.parse(appUrl)
  if (target === null || own === null) {
    return false
  }
  if (own.protocol === 'file:') {
    return target.protocol === 'file:' && target.pathname === own.pathname
  }
  return target.origin === own.origin
}
