import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { app, BrowserWindow, ipcMain, Notification, session } from 'electron'
import { CHANNELS, type AppEvent } from '../shared/types'
import { Backend, type IncidentNotice } from './backend'
import { registerIpc } from './ipc'
import { noticeText } from './notify'
import { isAppUrl, secureWebPreferences } from './security'

const devUrl = process.env.ELECTRON_RENDERER_URL
const rendererFile = join(__dirname, '../renderer/index.html')
const appUrl = devUrl || pathToFileURL(rendererFile).href

if (process.env.PULSEOPS_USER_DATA) {
  app.setPath('userData', process.env.PULSEOPS_USER_DATA)
}

let mainWindow: BrowserWindow | null = null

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
  window.on('closed', () => {
    mainWindow = null
  })
  if (devUrl) {
    void window.loadURL(devUrl)
  } else {
    void window.loadFile(rendererFile)
  }
  return window
}

const send = (event: AppEvent): void => {
  if (mainWindow !== null && !mainWindow.isDestroyed()) {
    mainWindow.webContents.send(CHANNELS.event, event)
  }
}

const notify = (notice: IncidentNotice): void => {
  const text = noticeText(notice)
  if (text !== null && Notification.isSupported()) {
    new Notification(text).show()
  }
}

const createBackend = (): Backend => {
  // The Python sources and venv live next to the app; packaging is not set up.
  const backendDirectory = join(app.getAppPath(), 'backend')
  const data = app.getPath('userData')
  return new Backend(
    {
      python:
        process.env.PULSEOPS_PYTHON ||
        join(backendDirectory, '.venv', 'Scripts', 'python.exe'),
      backendDirectory,
      database: process.env.PULSEOPS_DB || join(data, 'pulseops.sqlite3'),
      seed: process.env.PULSEOPS_SEED || '',
      prefix: process.env.PULSEOPS_PREFIX || 'PULSE:',
      logDirectory: join(data, 'logs'),
      restartDelayMs: Number(process.env.PULSEOPS_RESTART_DELAY_MS) || 1000
    },
    send,
    notify
  )
}

const main = (): void => {
  // Two instances would start two IOCs publishing the same PV names.
  if (!app.requestSingleInstanceLock()) {
    app.quit()
    return
  }
  let backend: Backend | null = null
  let stopped = false

  app.on('second-instance', () => {
    if (mainWindow !== null) {
      mainWindow.focus()
    }
  })

  void app.whenReady().then(() => {
    app.setAppUserModelId('PulseOps')
    session.defaultSession.setPermissionRequestHandler((_contents, _permission, callback) =>
      callback(false)
    )
    backend = createBackend()
    registerIpc(ipcMain, backend, (frame) => {
      if (mainWindow === null || frame !== mainWindow.webContents.mainFrame) {
        return false
      }
      return isAppUrl(mainWindow.webContents.mainFrame.url, appUrl)
    })
    backend.start()
    mainWindow = createWindow()
  })

  app.on('window-all-closed', () => app.quit())

  // Wait for the Python processes to exit before the app does.
  app.on('before-quit', (event) => {
    if (backend === null || stopped) {
      return
    }
    event.preventDefault()
    void backend.stop().finally(() => {
      stopped = true
      app.quit()
    })
  })
}

main()
