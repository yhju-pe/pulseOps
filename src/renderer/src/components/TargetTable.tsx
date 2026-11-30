import type { TargetConfig } from '../../../shared/types'
import { cn } from '../lib/cn'
import { address, clock, latency } from '../lib/format'
import { useStore } from '../store'
import { useTargetView } from '../useTargetView'
import { StatusBadge } from './StatusBadge'

const Row = ({ target, selected }: { target: TargetConfig; selected: boolean }) => {
  const select = useStore((store) => store.select)
  const { view, runtime } = useTargetView(target)
  const sample = runtime ? runtime.sample : null

  return (
    <tr
      data-target={target.name}
      aria-current={selected ? 'true' : undefined}
      onClick={() => select(target.id)}
      className={cn(
        'cursor-pointer border-t border-line',
        selected ? 'bg-raised' : 'hover:bg-raised/60'
      )}
    >
      <td className="px-3 py-2">
        <StatusBadge display={view.display} label={view.label} />
      </td>
      <th scope="row" className="max-w-48 px-3 py-2 text-left font-medium">
        <button type="button" className="block w-full truncate text-left">
          {target.name}
        </button>
        <span className="block truncate text-xs font-normal text-muted" title={address(target)}>
          {target.kind.toUpperCase()} · {address(target)}
        </span>
      </th>
      <td
        data-field="latency"
        className={cn('px-3 py-2 text-right tabular-nums', view.outdated && 'text-muted')}
      >
        {sample ? latency(sample.latencyMs) : '—'}
        {view.outdated && sample ? <span className="block text-xs">과거 값</span> : null}
      </td>
      <td data-field="received" className="px-3 py-2 text-right tabular-nums text-muted">
        {sample ? clock(sample.receivedAt) : '—'}
      </td>
    </tr>
  )
}

export const TargetTable = ({ selectedId }: { selectedId: string }) => {
  const targets = useStore((store) => store.app.targets)

  if (targets.length === 0) {
    return (
      <p className="p-8 text-center text-muted">
        등록된 대상이 없습니다. “대상 추가”로 감시할 HTTP 주소나 TCP 포트를 등록하세요.
      </p>
    )
  }
  return (
    <table className="w-full table-fixed border-collapse">
      <caption className="sr-only">감시 대상 목록. 이름을 선택하면 상세 정보가 표시됩니다.</caption>
      <thead className="sticky top-0 bg-surface text-xs text-muted">
        <tr>
          <th scope="col" className="w-36 px-3 py-2 text-left font-medium">
            상태
          </th>
          <th scope="col" className="px-3 py-2 text-left font-medium">
            대상
          </th>
          <th scope="col" className="w-24 px-3 py-2 text-right font-medium">
            응답 시간
          </th>
          <th scope="col" className="w-24 px-3 py-2 text-right font-medium">
            마지막 수신
          </th>
        </tr>
      </thead>
      <tbody>
        {targets.map((target) => (
          <Row key={target.id} target={target} selected={target.id === selectedId} />
        ))}
      </tbody>
    </table>
  )
}
