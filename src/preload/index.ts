import { contextBridge, ipcRenderer, type IpcRendererEvent } from 'electron'
import { CHANNELS, type PulseOpsApi } from '../shared/types'

// The renderer sees exactly these functions. ipcRenderer itself, channel names
// and the IPC event object are never exposed.
const api: PulseOpsApi = {
  getSnapshot: () => ipcRenderer.invoke(CHANNELS.snapshot),
  onEvent: (listener) => {
    if (typeof listener !== 'function') {
      throw new TypeError('listener must be a function')
    }
    const forward = (_event: IpcRendererEvent, payload: Parameters<typeof listener>[0]) =>
      listener(payload)
    ipcRenderer.on(CHANNELS.event, forward)
    return () => {
      ipcRenderer.removeListener(CHANNELS.event, forward)
    }
  },
  sendCommand: (targetId, command) =>
    ipcRenderer.invoke(CHANNELS.command, targetId, command),
  addTarget: (input) => ipcRenderer.invoke(CHANNELS.addTarget, input),
  updateTarget: (targetId, input) =>
    ipcRenderer.invoke(CHANNELS.updateTarget, targetId, input),
  removeTarget: (targetId) => ipcRenderer.invoke(CHANNELS.removeTarget, targetId),
  listIncidents: () => ipcRenderer.invoke(CHANNELS.incidents)
}

contextBridge.exposeInMainWorld('pulseops', api)
