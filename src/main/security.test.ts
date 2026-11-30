import { describe, expect, it } from 'vitest'
import { contentSecurityPolicy } from '../shared/csp'
import { isAppUrl, secureWebPreferences } from './security'

describe('secureWebPreferences', () => {
  it('isolates the renderer', () => {
    expect(secureWebPreferences('preload.js')).toEqual({
      preload: 'preload.js',
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true
    })
  })
})

describe('isAppUrl', () => {
  const file = 'file:///C:/app/out/renderer/index.html'

  it('accepts only the built page', () => {
    expect(isAppUrl(file, file)).toBe(true)
    expect(isAppUrl(`${file}#detail`, file)).toBe(true)
    expect(isAppUrl('file:///C:/app/out/renderer/other.html', file)).toBe(false)
    expect(isAppUrl('https://example.com/', file)).toBe(false)
  })

  it('compares origins for the dev server', () => {
    expect(isAppUrl('http://localhost:5173/x', 'http://localhost:5173/')).toBe(true)
    expect(isAppUrl('http://localhost:5174/', 'http://localhost:5173/')).toBe(false)
    expect(isAppUrl('not a url', 'http://localhost:5173/')).toBe(false)
  })
})

describe('contentSecurityPolicy', () => {
  it('forbids inline scripts in the build', () => {
    expect(contentSecurityPolicy(false)).toContain("script-src 'self';")
    expect(contentSecurityPolicy(false)).not.toContain('ws://')
  })
})
