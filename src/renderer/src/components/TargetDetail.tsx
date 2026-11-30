import { BellRing, Pause, Pencil, Play, RefreshCw, Trash2 } from 'lucide-react'
import { useState } from 'react'
import type { CommandName, TargetConfig } from '../../../shared/types'
import { cn } from '../lib/cn'
import { address, clock, latency, SERVICE_LABELS } from '../lib/format'
import { useTargetView } from '../useTargetView'
import { LatencyChart } from './LatencyChart'
import { StatusBadge } from './StatusBadge'
import { Button } from './ui/button'

interface Props {
  target: TargetConfig
  onEdit: () => void
  onRemove: () => void
}

const Fact = ({ label, value }: { label: string; value: string }) => (
  <div className="rounded border border-line bg-bg px-3 py-2">
    <dt className="text-xs text-muted">{label}</dt>
    <dd className="m-0 tabular-nums">{value}</dd>
  </div>
)

export const TargetDetail = ({ target, onEdit, onRemove }: Props) => {
  const { view, runtime } = useTargetView(target)
  const sample = runtime ? runtime.sample : null
  const incident = runtime ? runtime.incident : 'NONE'
  const [busy, setBusy] = useState<CommandName | ''>('')
  const [error, setError] = useState('')

  // The screen changes only when the IOC publishes the new state.
  const run = async (command: CommandName) => {
    setBusy(command)
    setError('')
    const result = await window.pulseops.sendCommand(target.id, command)
    setBusy('')
    if (!result.ok) {
      setError(`명령 실패: ${result.error}`)
    }
  }
  const idle = busy === ''
  const { actions } = view

  return (
    <section aria-label={`${target.name} 상세`} className="space-y-3 p-4">
      <header>
        <h2 className="truncate text-base font-semibold">{target.name}</h2>
        <p className="break-all text-xs text-muted">{address(target)}</p>
        <StatusBadge display={view.display} label={view.label} className="mt-2 text-base" />
        {incident !== 'NONE' ? (
          <span className="ml-3 text-xs text-muted" data-field="incident">
            {incident === 'OPEN' ? '장애 진행 중 · 미확인' : '장애 진행 중 · 확인함'}
          </span>
        ) : null}
      </header>

      {view.outdated && sample ? (
        <p data-field="outdated" className="rounded border border-stale/60 bg-bg px-3 py-2">
          아래는 <strong>현재 값이 아닙니다</strong>. {clock(sample.receivedAt)}에 마지막으로 받은
          상태는 {SERVICE_LABELS[sample.state]}입니다.
        </p>
      ) : null}

      <dl className={cn('grid grid-cols-2 gap-2', view.outdated && 'text-muted')}>
        <Fact label="응답 시간" value={sample ? latency(sample.latencyMs) : '—'} />
        <Fact
          label="연속 실패 / 장애 기준"
          value={sample ? `${sample.fails} / ${target.failureThreshold}` : '—'}
        />
        <Fact label="마지막 결과" value={sample ? sample.message : '—'} />
        <Fact label="마지막 점검 시각" value={sample ? clock(sample.timestamp) : '—'} />
        <Fact label="점검 주기 / 타임아웃" value={`${target.intervalS}초 / ${target.timeoutS}초`} />
        <Fact label="지연 기준" value={`${target.degradedMs} ms`} />
      </dl>

      <div role="group" aria-label="대상 조작" className="flex flex-wrap gap-2">
        <Button disabled={!actions.pause || !idle} onClick={() => void run('pause')}>
          <Pause aria-hidden className="size-4" />
          일시 중지
        </Button>
        <Button disabled={!actions.resume || !idle} onClick={() => void run('resume')}>
          <Play aria-hidden className="size-4" />
          재개
        </Button>
        <Button disabled={!actions.check || !idle} onClick={() => void run('check')}>
          <RefreshCw aria-hidden className="size-4" />
          지금 점검
        </Button>
        <Button
          variant="primary"
          disabled={!actions.ack || !idle}
          onClick={() => void run('ack')}
        >
          <BellRing aria-hidden className="size-4" />
          장애 확인
        </Button>
        <Button disabled={!actions.edit} onClick={onEdit}>
          <Pencil aria-hidden className="size-4" />
          수정
        </Button>
        <Button variant="danger" disabled={!actions.remove} onClick={onRemove}>
          <Trash2 aria-hidden className="size-4" />
          삭제
        </Button>
      </div>
      <p role="status" className="min-h-5 text-down">
        {error}
      </p>

      <LatencyChart targetId={target.id} degradedMs={target.degradedMs} />
    </section>
  )
}
