/** Content-Security-Policy of the renderer page. */
export const contentSecurityPolicy = (development: boolean): string => {
  const scripts = development ? "'self' 'unsafe-inline'" : "'self'"
  const connections = development ? "'self' ws://localhost:*" : "'self'"
  return [
    "default-src 'self'",
    `script-src ${scripts}`,
    // Recharts positions elements with inline styles.
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data:",
    `connect-src ${connections}`,
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'none'"
  ].join('; ')
}
