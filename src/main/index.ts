import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { app, BrowserWindow, session } from 'electron'
import { isAppUrl, secureWebPreferences } from './security'

const devUrl = process.env.ELECTRON_RENDERER_URL
const rendererFile = join(__dirname, '../renderer/index.html')
const appUrl = devUrl || pathToFileURL(rendererFile).href

const createWindow = (): BrowserWindow => {
  const window = new BrowserWindow({
    width: 1280,
    height: 800,
    minWidth: 960,
    minHeight: 600,
    show: false,
    backgroundColor: '#0f1216',
    autoHideMenuBar: true,
    title: 'PulseOps',
    webPreferences: secureWebPreferences(join(__dirname, '../preload/index.js'))
  })
  // Tests keep the window hidden; screenshots and E2E still render it.
  if (process.env.PULSEOPS_HIDDEN !== '1') {
    window.once('ready-to-show', () => window.show())
  }
  window.webContents.setWindowOpenHandler(() => ({ action: 'deny' }))
  window.webContents.on('will-navigate', (event, url) => {
    if (!isAppUrl(url, appUrl)) {
      event.preventDefault()
    }
  })
  if (devUrl) {
    void window.loadURL(devUrl)
  } else {
    void window.loadFile(rendererFile)
  }
  return window
}

app.whenReady().then(() => {
  session.defaultSession.setPermissionRequestHandler((_contents, _permission, callback) =>
    callback(false)
  )
  createWindow()
})

app.on('window-all-closed', () => app.quit())
