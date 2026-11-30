import type { CloseReason, ServiceState, TargetConfig } from '../../../shared/types'

const two = (value: number): string => String(value).padStart(2, '0')

export const clock = (seconds: number): string => {
  const date = new Date(seconds * 1000)
  return `${two(date.getHours())}:${two(date.getMinutes())}:${two(date.getSeconds())}`
}

export const dateTime = (seconds: number): string => {
  const date = new Date(seconds * 1000)
  const day = `${date.getFullYear()}-${two(date.getMonth() + 1)}-${two(date.getDate())}`
  return `${day} ${clock(seconds)}`
}

export const latency = (ms: number | null): string =>
  ms === null ? '—' : `${ms < 10 ? ms.toFixed(1) : Math.round(ms)} ms`

export const address = (target: TargetConfig): string =>
  target.kind === 'http' ? target.url : `${target.host}:${target.port}`

export const SERVICE_LABELS: Record<ServiceState, string> = {
  UNKNOWN: '점검 전(UNKNOWN)',
  UP: '정상(UP)',
  DEGRADED: '지연·재시도(DEGRADED)',
  DOWN: '장애(DOWN)',
  PAUSED: '일시 중지(PAUSED)'
}

export const CLOSE_LABELS: Record<CloseReason, string> = {
  recovered: '복구',
  paused: '모니터링 중지로 종료',
  reconfigured: '대상 주소 변경으로 종료',
  deleted: '대상 삭제로 종료'
}
