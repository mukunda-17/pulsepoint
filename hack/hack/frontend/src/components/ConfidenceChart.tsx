import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { ConfidencePoint } from '../types'
import { Bar } from './ui'

export function ConfidenceChart({ points }: { points: ConfidencePoint[] }) {
  const latest = points[points.length - 1]
  const data = points.map((p) => ({
    round: `Pass ${p.round}`,
    Support: Math.round(p.prosecution * 100),
    Challenges: Math.round(p.defence * 100),
  }))

  return (
    <div className="confidence">
      {latest && (
        <div className="conf-bars">
          <Bar label="Support strength" value={latest.prosecution} color="#3d9a6a" />
          <Bar
            label="Challenge strength"
            value={latest.defence}
            color="#c45c5c"
          />
        </div>
      )}
      {points.length > 1 && (
        <div className="conf-chart">
          <ResponsiveContainer width="100%" height={140}>
            <LineChart
              data={data}
              margin={{ top: 8, right: 8, left: -20, bottom: 0 }}
            >
              <CartesianGrid stroke="#e6e2d9" strokeDasharray="3 3" />
              <XAxis dataKey="round" stroke="#8a8478" fontSize={11} />
              <YAxis domain={[0, 100]} stroke="#8a8478" fontSize={11} />
              <Tooltip
                contentStyle={{
                  background: '#fffdf8',
                  border: '1px solid #ddd6c8',
                  borderRadius: 8,
                  fontSize: 12,
                }}
              />
              <Line
                type="monotone"
                dataKey="Support"
                stroke="#3d9a6a"
                strokeWidth={2}
                dot={{ r: 3 }}
              />
              <Line
                type="monotone"
                dataKey="Challenges"
                stroke="#c45c5c"
                strokeWidth={2}
                dot={{ r: 3 }}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  )
}
