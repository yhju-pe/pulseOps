import { memo } from 'react'
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from 'recharts'
import type { HistoryPoint } from '../../../shared/types'
import { clock, latency } from '../lib/format'
import { useStore } from '../store'

const NO_POINTS: HistoryPoint[] = []
const AXIS = { fontSize: 11, fill: 'var(--color-muted)' }

interface Props {
  targetId: string
  degradedMs: number
}

// memo: the surrounding panel renders every second, the chart only on new points.
export const LatencyChart = memo(({ targetId, degradedMs }: Props) => {
  const history = useStore((store) => {
    const runtime = store.app.runtime[targetId]
    return runtime ? runtime.history : NO_POINTS
  })
  const measured = history.filter((point) => point.latencyMs !== null)
  const last = measured.at(-1)

  return (
    <figure className="m-0">
      <figcaption className="mb-1 flex justify-between text-xs text-muted">
        <span>응답 시간 (최근 {history.length}회, 빈 구간은 측정 없음)</span>
        <span>점선: 지연 기준 {degradedMs} ms</span>
      </figcaption>
      <div
        role="img"
        aria-label={`응답 시간 차트. 측정 ${measured.length}회${
          last ? `, 마지막 ${latency(last.latencyMs)}` : ''
        }`}
        data-points={history.length}
        data-gaps={history.length - measured.length}
        className="h-44"
      >
        {measured.length === 0 ? (
          <p className="pt-16 text-center text-muted">측정값이 없습니다.</p>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={history} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
              <CartesianGrid stroke="var(--color-line)" vertical={false} />
              <XAxis
                dataKey="time"
                type="number"
                domain={['dataMin', 'dataMax']}
                tickFormatter={clock}
                tick={AXIS}
                stroke="var(--color-line)"
                minTickGap={48}
              />
              <YAxis
                width={52}
                tick={AXIS}
                stroke="var(--color-line)"
                tickFormatter={(value: number) => `${value}`}
                unit=""
              />
              <Tooltip
                isAnimationActive={false}
                labelFormatter={(value) => clock(Number(value))}
                formatter={(value) => [latency(Number(value)), '응답 시간']}
                contentStyle={{
                  background: 'var(--color-raised)',
                  border: '1px solid var(--color-line)'
                }}
              />
              <ReferenceLine y={degradedMs} stroke="var(--color-slow)" strokeDasharray="4 4" />
              <Line
                dataKey="latencyMs"
                stroke="var(--color-accent)"
                strokeWidth={1.5}
                dot={{ r: 1.5 }}
                connectNulls={false}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        )}
      </div>
    </figure>
  )
})
