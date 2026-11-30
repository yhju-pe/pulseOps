import { resolve } from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'electron-vite'
import type { Plugin } from 'vite'
import { contentSecurityPolicy } from './src/shared/csp'

// The dev server needs a looser policy (React refresh, websocket) than the build.
const injectCsp = (): Plugin => ({
  name: 'pulseops-csp',
  transformIndexHtml: (_html, context) => [
    {
      tag: 'meta',
      attrs: {
        'http-equiv': 'Content-Security-Policy',
        content: contentSecurityPolicy(context.server !== undefined)
      },
      injectTo: 'head-prepend'
    }
  ]
})

export default defineConfig({
  main: {},
  preload: {},
  renderer: {
    root: resolve(__dirname, 'src/renderer'),
    build: { rollupOptions: { input: resolve(__dirname, 'src/renderer/index.html') } },
    plugins: [react(), tailwindcss(), injectCsp()]
  }
})
