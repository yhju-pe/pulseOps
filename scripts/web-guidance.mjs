// Runs the pinned Modern Web Guidance CLI with usage telemetry disabled.
//   npm run web-guidance -- search "<query>"
//   npm run web-guidance -- retrieve "<guide-id>"
// Read-only commands only: "install" and "update" would change agent settings.
const command = process.argv[2]

if (!['search', 'retrieve', 'list'].includes(command)) {
  console.error('usage: npm run web-guidance -- <search|retrieve|list> [argument]')
  process.exit(1)
}

process.env.DISABLE_TELEMETRY = '1'
await import('../node_modules/modern-web-guidance/skills/modern-web-guidance/modern-web.mjs')
