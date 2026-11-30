import { contextBridge } from 'electron'

// The renderer sees exactly these members. ipcRenderer itself is never exposed.
contextBridge.exposeInMainWorld('pulseops', {
  platform: process.platform
})
