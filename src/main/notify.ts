import type { IncidentNotice } from './backend'

/**
 * Desktop notification for the changes an operator must not miss. Acknowledging,
 * pausing or deleting is the operator's own action and is not announced.
 */
export const noticeText = (
  notice: IncidentNotice
): { title: string; body: string } | null => {
  if (notice.kind === 'opened') {
    return { title: `장애 발생: ${notice.targetName}`, body: notice.message }
  }
  if (notice.kind === 'recovered') {
    return { title: `복구: ${notice.targetName}`, body: notice.message }
  }
  return null
}
