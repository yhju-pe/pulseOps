/**
 * Validation of renderer input. The main process trusts nothing it receives over
 * IPC; the IOC validates targets once more because it owns the data.
 */
import type { CommandName, Result, TargetInput } from './types'

const ID_PATTERN = /^[A-Za-z0-9_-]{1,20}$/
const COMMANDS: readonly string[] = ['pause', 'resume', 'check', 'ack']
const INPUT_KEYS: readonly string[] = [
  'name',
  'kind',
  'url',
  'host',
  'port',
  'intervalS',
  'timeoutS',
  'degradedMs',
  'failureThreshold'
]

const fail = (error: string): { ok: false; error: string } => ({ ok: false, error })

export const isTargetId = (value: unknown): value is string =>
  typeof value === 'string' && ID_PATTERN.test(value)

export const isCommand = (value: unknown): value is CommandName =>
  typeof value === 'string' && COMMANDS.includes(value)

const isNumberBetween = (value: unknown, low: number, high: number): value is number =>
  typeof value === 'number' && Number.isFinite(value) && value >= low && value <= high

export const parseTargetInput = (value: unknown): Result<TargetInput> => {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    return fail('대상 정보가 올바르지 않습니다.')
  }
  const input = value as Record<string, unknown>
  if (Object.keys(input).some((key) => !INPUT_KEYS.includes(key))) {
    return fail('알 수 없는 항목이 있습니다.')
  }
  const { name, kind, url, host, port } = input
  const { intervalS, timeoutS, degradedMs, failureThreshold } = input
  if (typeof name !== 'string' || name.trim() === '' || name.length > 60) {
    return fail('이름은 1~60자로 입력하세요.')
  }
  if (kind !== 'http' && kind !== 'tcp') {
    return fail('유형은 HTTP 또는 TCP입니다.')
  }
  if (typeof url !== 'string' || typeof host !== 'string') {
    return fail('주소가 올바르지 않습니다.')
  }
  if (kind === 'http') {
    const parsed = URL.parse(url)
    const web = parsed !== null && ['http:', 'https:'].includes(parsed.protocol)
    if (!web || url.length > 500) {
      return fail('URL은 http:// 또는 https:// 주소여야 합니다.')
    }
    if (parsed.username !== '' || parsed.password !== '') {
      return fail('URL에 사용자 이름이나 비밀번호를 넣을 수 없습니다.')
    }
  } else {
    if (host === '' || host.length > 253 || /\s/.test(host)) {
      return fail('호스트를 입력하세요.')
    }
    if (!isNumberBetween(port, 1, 65535) || !Number.isInteger(port)) {
      return fail('포트는 1~65535의 정수입니다.')
    }
  }
  if (!isNumberBetween(intervalS, 0.2, 3600)) {
    return fail('점검 주기는 0.2~3600초입니다.')
  }
  if (!isNumberBetween(timeoutS, 0.1, 60)) {
    return fail('타임아웃은 0.1~60초입니다.')
  }
  if (!isNumberBetween(degradedMs, 1, 600000)) {
    return fail('지연 기준은 1~600000ms입니다.')
  }
  if (!isNumberBetween(failureThreshold, 1, 20) || !Number.isInteger(failureThreshold)) {
    return fail('장애 판정 실패 횟수는 1~20의 정수입니다.')
  }
  return {
    ok: true,
    value: {
      name: name.trim(),
      kind,
      url: kind === 'http' ? url : '',
      host: kind === 'tcp' ? host : '',
      port: kind === 'tcp' ? (port as number) : 0,
      intervalS,
      timeoutS,
      degradedMs,
      failureThreshold
    }
  }
}
