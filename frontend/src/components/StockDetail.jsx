import { Bot } from 'lucide-react'

function fmtVolume(v) {
  if (v == null) return '—'
  if (v >= 1_000_000) return `${(v / 1_000_000).toFixed(1)}M`
  if (v >= 1_000) return `${(v / 1_000).toFixed(0)}K`
  return String(v)
}

function StatTile({ label, value, valueClass = '' }) {
  return (
    <div className="stat-card">
      <span className="text-xs text-gray-500">{label}</span>
      <span className={`text-2xl font-bold text-gray-900 ${valueClass}`}>{value}</span>
    </div>
  )
}

function RangeBar({ low, high, position }) {
  const hasMarker = low != null && high != null && position != null
  return (
    <div className="stat-card">
      <span className="text-xs text-gray-500">52-Week Range</span>
      <div className="relative h-2 bg-gray-100 rounded-full mt-3">
        {hasMarker && (
          <div
            className="absolute top-1/2 -translate-y-1/2 -translate-x-1/2 w-3 h-3 bg-brand-600 rounded-full border-2 border-white shadow"
            style={{ left: `${position}%` }}
          />
        )}
      </div>
      <div className="flex items-center justify-between mt-2 text-xs text-gray-500">
        <span>{low != null ? `$${low.toFixed(2)}` : '—'}</span>
        <span>{high != null ? `$${high.toFixed(2)}` : '—'}</span>
      </div>
    </div>
  )
}

export default function StockDetail({ data, loading, error, symbol }) {
  if (error) {
    return (
      <div className="card p-8 text-center text-gray-500">
        <p className="text-sm">Couldn't find "{symbol}" — double-check the ticker.</p>
      </div>
    )
  }

  if (!data) {
    if (loading) {
      return (
        <div className="space-y-4 animate-pulse">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            {[...Array(4)].map((_, i) => <div key={i} className="stat-card h-20 skeleton" />)}
          </div>
          <div className="card p-5 space-y-2">
            <div className="h-3 skeleton rounded w-full" />
            <div className="h-3 skeleton rounded w-5/6" />
            <div className="h-3 skeleton rounded w-4/6" />
          </div>
        </div>
      )
    }
    return (
      <div className="card p-12 text-center text-gray-400">
        <p className="text-sm">Search for a ticker to see its live price and AI snapshot.</p>
      </div>
    )
  }

  const q = data.quote || {}
  const isUp = (q.change_pct ?? 0) >= 0

  return (
    <div className="space-y-4 animate-fade-in relative">
      {loading && (
        <div className="absolute -top-2 left-0 right-0 h-0.5 bg-brand-100 overflow-hidden rounded-full">
          <div className="h-full w-1/3 bg-brand-600 animate-pulse rounded-full" />
        </div>
      )}

      <div className="flex items-baseline gap-3 flex-wrap">
        <h1 className="text-2xl font-bold text-gray-900">{q.symbol || symbol || '—'}</h1>
        <span className="text-gray-500">{q.name || '—'}</span>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <StatTile label="Price" value={q.price != null ? `$${q.price.toFixed(2)}` : '—'} />
        <StatTile
          label="Change"
          value={q.change_pct != null ? `${isUp ? '+' : ''}${q.change_pct.toFixed(2)}%` : '—'}
          valueClass={q.change_pct == null ? '' : isUp ? 'text-up' : 'text-down'}
        />
        <StatTile label="Volume" value={fmtVolume(q.volume)} />
        <RangeBar low={q.low_52w} high={q.high_52w} position={q.range_position_pct} />
      </div>

      <div className="card p-5">
        <div className="flex items-center gap-2 mb-3">
          <Bot size={16} className="text-brand-600" />
          <span className="font-semibold text-gray-700 text-sm">AI Snapshot</span>
        </div>
        {loading && !data.analysis ? (
          <div className="space-y-2 animate-pulse">
            <div className="h-3 skeleton rounded w-full" />
            <div className="h-3 skeleton rounded w-5/6" />
            <div className="h-3 skeleton rounded w-4/6" />
          </div>
        ) : data.analysis ? (
          <p className="text-sm text-gray-600 leading-relaxed">{data.analysis}</p>
        ) : (
          <p className="text-sm text-gray-400 italic">AI analysis unavailable</p>
        )}
      </div>
    </div>
  )
}
