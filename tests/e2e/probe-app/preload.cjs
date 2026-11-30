const { contextBridge } = require('electron')

if (process.contextIsolated) {
  contextBridge.exposeInMainWorld('probe', { ping: () => 'pong' })
}
