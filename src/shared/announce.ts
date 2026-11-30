/**
 * Screen reader announcements for state *changes* only, never for every sample.
 * Outages and communication loss interrupt; everything else waits politely.
 */
import type { CommState } from './types'
import { DISPLAY_LABELS, type Display } from './view'

export interface Observed {
  comm: CommState
  targets: Record<string, { name: string; display: Display }>
}

export interface Announcement {
  urgent: string[]
  polite: string[]
}

export const announce = (before: Observed, after: Observed): Announcement => {
  const result: Announcement = { urgent: [], polite: [] }
  if (before.comm !== after.comm) {
    if (after.comm === 'CONNECTED') {
      result.polite.push('통신이 복구됐습니다.')
    } else {
      const label = DISPLAY_LABELS[after.comm === 'STALE' ? 'stale' : 'disconnected']
      result.urgent.push(`${label}: 화면의 값은 현재 상태가 아닙니다.`)
    }
    // One message about the connection, not one per target.
    return result
  }
  if (after.comm !== 'CONNECTED') {
    return result
  }
  for (const [id, next] of Object.entries(after.targets)) {
    const previous = before.targets[id]
    if (!previous || previous.display === next.display) {
      continue
    }
    const text = `${next.name}: ${DISPLAY_LABELS[next.display]}`
    if (next.display === 'down') {
      result.urgent.push(text)
    } else {
      result.polite.push(text)
    }
  }
  return result
}
