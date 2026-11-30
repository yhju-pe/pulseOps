// Throwaway Electron app used only to prove that Playwright can drive Electron
// on this machine. It is NOT the PulseOps application (that is task UI-01).
const path = require('node:path')
const { app, BrowserWindow } = require('electron')

// Set by the negative control to prove that the checks can fail.
const insecure = process.env.PROBE_INSECURE === '1'

app.whenReady().then(() => {
  const window = new BrowserWindow({
    show: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      contextIsolation: !insecure,
      nodeIntegration: insecure,
      sandbox: !insecure
    }
  })
  window.loadFile(path.join(__dirname, 'index.html'))
})

app.on('window-all-closed', () => app.quit())
