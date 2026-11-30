import { create } from 'zustand'
import { initialState, reduce } from '../../shared/state'
import type { AppEvent, AppState } from '../../shared/types'

interface Store {
  app: AppState
  /** Seconds. Advances every second so that silence can be noticed. */
  now: number
  selectedId: string
  apply: (event: AppEvent) => void
  load: (snapshot: AppState) => void
  select: (targetId: string) => void
  tick: () => void
}

const seconds = (): number => Date.now() / 1000

export const useStore = create<Store>()((set) => ({
  app: initialState(),
  now: seconds(),
  selectedId: '',
  apply: (event) => set((store) => ({ app: reduce(store.app, event) })),
  load: (snapshot) => set({ app: snapshot }),
  select: (selectedId) => set({ selectedId }),
  tick: () => set({ now: seconds() })
}))

/**
 * Connects the store to the main process. Called once from main.tsx, outside of
 * React, so remounting components can never add a second subscription.
 *
 * IPC messages arrive in order: events sent before the snapshot reply are already
 * contained in the snapshot, later events are applied on top of it.
 */
export const connectStore = (): (() => void) => {
  const { apply, load, tick } = useStore.getState()
  const unsubscribe = window.pulseops.onEvent(apply)
  void window.pulseops.getSnapshot().then(load)
  const timer = setInterval(tick, 1000)
  return () => {
    unsubscribe()
    clearInterval(timer)
  }
}
