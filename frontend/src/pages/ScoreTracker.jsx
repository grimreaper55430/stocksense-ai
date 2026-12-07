import { useEffect, useState } from 'react'
import { Target, RefreshCw } from 'lucide-react'
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell, ReferenceLine } from 'recharts'
import api from '../utils/api'

export default function ScoreTracker() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const fetchAccuracy = () => {
    setLoading(true)
    setError('')
    api.get('/scores/accuracy')
      .then(res => setData(res.data))
      .catch(err => setError(err.message))
      .finally(() => setLoading(false))
  }

  useEffect(() => { fetchAccuracy() }, [])

  const chartData = (data?.buckets || []).map(b => ({
    ...b,
    avg_return: b.avg_return ?? 0,
  }))

  return (
    <div className="space-y-5 animate-fade-in">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div className="flex items-center gap-2">
          <Target size={20} className="text-brand-600" />
          <h1 className="text-xl font-bold text-gray-900">Accuracy</h1>
          {data && (
            <span className="text-sm text-gray-400">({data.total_filled} filled score{data.total_filled === 1 ? '' : 's'})</span>
          )}
        </div>
        <button onClick={fetchAccuracy} className="btn-secondary flex items-center gap-1.5" disabled={loading}>
          <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
          Refresh
        </button>
      </div>

      {loading ? (
        <div className="card p-6">
          <div className="skeleton h-72 w-full" />
        </div>
      ) : error ? (
        <div className="card p-16 text-center">
          <p className="text-sm text-red-500 mb-3">{error}</p>
          <button onClick={fetchAccuracy} className="btn-secondary">Try again</button>
        </div>
      ) : !data || data.total_filled < 20 ? (
        <div className="card p-16 text-center">
          <Target size={36} className="mx-auto mb-3 text-gray-300" />
          <h3 className="font-semibold text-gray-700 mb-1">Building data…</h3>
          <p className="text-sm text-gray-400">
            {data?.message || `${data?.total_filled ?? 0} scores logged, need 20 filled to show the accuracy chart.`}
            {' '}Check back in 2 weeks.
          </p>
        </div>
      ) : (
        <div className="card p-6">
          <h3 className="font-semibold text-gray-700 mb-1">Average 5-day return by AI score</h3>
          <p className="text-xs text-gray-400 mb-4">
            Does a higher score actually predict a better 5-day return? Bars above zero mean yes.
          </p>
          <ResponsiveContainer width="100%" height={320}>
            <BarChart data={chartData} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" vertical={false} />
              <XAxis dataKey="score_range" tick={{ fontSize: 12, fill: '#6b7280' }} axisLine={{ stroke: '#e5e7eb' }} tickLine={false} />
              <YAxis tick={{ fontSize: 12, fill: '#6b7280' }} axisLine={false} tickLine={false} unit="%" />
              <ReferenceLine y={0} stroke="#9ca3af" />
              <Tooltip
                formatter={(value, name, props) => [`${value}% (n=${props.payload.count})`, 'Avg 5-day return']}
                labelFormatter={label => `Score ${label}`}
                contentStyle={{ borderRadius: 8, borderColor: '#e5e7eb', fontSize: 13 }}
              />
              <Bar dataKey="avg_return" radius={[4, 4, 4, 4]}>
                {chartData.map((entry, i) => (
                  <Cell key={i} fill={entry.avg_return >= 0 ? '#059669' : '#ef4444'} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  )
}
