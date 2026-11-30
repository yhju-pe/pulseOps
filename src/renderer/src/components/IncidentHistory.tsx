import { useEffect, useState } from 'react'
import type { Incident } from '../../../shared/types'
import { CLOSE_LABELS, dateTime } from '../lib/format'
import { useStore } from '../store'

const HEADINGS = ['대상', '발생', '원인', '확인(ACK)', '종료', '종료 구분']

export const IncidentHistory = () => {
  const revision = useStore((store) => store.app.incidentsRevision)
  const [incidents, setIncidents] = useState<Incident[]>([])
  const [error, setError] = useState('')

  // Reload from the database whenever the IOC reports a change.
  useEffect(() => {
    let current = true
    void window.pulseops.listIncidents().then((result) => {
      if (!current) {
        return
      }
      if (result.ok) {
        setIncidents(result.value)
        setError('')
      } else {
        setError(`이력을 불러오지 못했습니다: ${result.error}`)
      }
    })
    return () => {
      current = false
    }
  }, [revision])

  return (
    <section aria-label="장애 이력" className="flex min-h-0 flex-col">
      <h2 className="px-3 py-2 text-sm font-semibold">
        장애 이력 <span className="font-normal text-muted">{incidents.length}건</span>
      </h2>
      <p role="status" className="px-3 text-down">
        {error}
      </p>
      <div className="min-h-0 flex-1 overflow-auto">
        <table className="w-full border-collapse text-left">
          <thead className="sticky top-0 bg-surface text-xs text-muted">
            <tr>
              {HEADINGS.map((heading) => (
                <th key={heading} scope="col" className="px-3 py-1.5 font-medium">
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="tabular-nums">
            {incidents.map((incident) => (
              <tr key={incident.id} data-incident={incident.targetName} className="border-t border-line">
                <th scope="row" className="px-3 py-1.5 font-medium">
                  {incident.targetName}
                </th>
                <td className="px-3 py-1.5">{dateTime(incident.openedAt)}</td>
                <td className="px-3 py-1.5">{incident.openMessage}</td>
                <td className="px-3 py-1.5" data-field="acked">
                  {incident.ackedAt === null ? '미확인' : dateTime(incident.ackedAt)}
                </td>
                <td className="px-3 py-1.5">
                  {incident.closedAt === null ? '—' : dateTime(incident.closedAt)}
                </td>
                <td className="px-3 py-1.5" data-field="reason">
                  {incident.closeReason === null ? (
                    <strong className="text-down">진행 중</strong>
                  ) : (
                    CLOSE_LABELS[incident.closeReason]
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {incidents.length === 0 && error === '' ? (
          <p className="p-4 text-center text-muted">기록된 장애가 없습니다.</p>
        ) : null}
      </div>
    </section>
  )
}
