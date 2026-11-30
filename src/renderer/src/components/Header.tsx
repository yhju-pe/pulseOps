import { Plus } from 'lucide-react'
import type { CommState } from '../../../shared/types'
import { clock } from '../lib/format'
import { useStore } from '../store'
import { StatusBadge } from './StatusBadge'
import { Button } from './ui/button'

const COMM: Record<CommState, { display: 'up' | 'stale' | 'disconnected'; label: string }> = {
  CONNECTED: { display: 'up', label: 'IOC 통신 정상' },
  STALE: { display: 'stale', label: '데이터 정체' },
  DISCONNECTED: { display: 'disconnected', label: '통신 끊김' }
}

/** Counts of open incidents: the one number an operator must not miss. */
const useUnacknowledged = (): number =>
  useStore(
    (store) =>
      Object.values(store.app.runtime).filter((runtime) => runtime.incident === 'OPEN').length
  )

export const Header = ({ onAdd }: { onAdd: () => void }) => {
  const comm = useStore((store) => store.app.comm.state)
  const targets = useStore((store) => store.app.targets.length)
  // Same rule as the other commands: nothing while the data is not current.
  const ready = useStore(
    (store) => store.app.backend.ioc === 'ready' && store.app.comm.state === 'CONNECTED'
  )
  const unacknowledged = useUnacknowledged()

  return (
    <header className="flex items-center gap-4 border-b border-line bg-surface px-4 py-2">
      <h1 className="text-base font-semibold">PulseOps</h1>
      <span data-field="comm">
        <StatusBadge display={COMM[comm].display} label={COMM[comm].label} />
      </span>
      <span className="text-muted">대상 {targets}개</span>
      <span data-field="unacknowledged" className={unacknowledged ? 'text-down' : 'text-muted'}>
        미확인 장애 {unacknowledged}건
      </span>
      <Button variant="primary" className="ml-auto" disabled={!ready} onClick={onAdd}>
        <Plus aria-hidden className="size-4" />
        대상 추가
      </Button>
    </header>
  )
}

export const ConnectionBanner = () => {
  const comm = useStore((store) => store.app.comm)
  const backend = useStore((store) => store.app.backend)
  const stopped = backend.ioc === 'stopped' || backend.bridge === 'stopped'
  const problem = comm.state !== 'CONNECTED'

  if (!problem && !stopped && backend.error === '') {
    return null
  }
  return (
    <div data-field="banner" className="border-b border-stale/60 bg-raised px-4 py-2">
      {problem ? (
        <p>
          <strong>{comm.state === 'STALE' ? '데이터 정체' : '통신 끊김'}</strong>
          {comm.state === 'STALE'
            ? ' — IOC가 값을 갱신하지 않습니다.'
            : ' — IOC에 연결할 수 없어 다시 연결을 시도합니다.'}{' '}
          화면의 값은 마지막으로 받은 값이며 현재 상태가 아닙니다.
          {comm.since > 0 ? ` (${clock(comm.since)}부터)` : ''}
        </p>
      ) : null}
      {stopped ? <p>백엔드 프로세스가 종료되어 다시 시작합니다.</p> : null}
      {backend.error ? <p className="text-down">백엔드 오류: {backend.error}</p> : null}
    </div>
  )
}
