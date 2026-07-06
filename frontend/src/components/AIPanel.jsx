import { AlertTriangle, TrendingUp, TrendingDown, Minus, Bot } from 'lucide-react'

function VerdictBadge({ verdict }) {
  if (verdict === 'BUY') return <span className="badge-buy text-base px-4 py-1">BUY</span>
  if (verdict === 'AVOID') return <span className="badge-avoid text-base px-4 py-1">AVOID</span>
  return <span className="badge-watch text-base px-4 py-1">WATCH</span>
}

function ConfidenceBar({ value }) {
  const color = value >= 75 ? 'bg-emerald-500' : value >= 55 ? 'bg-amber-500' : 'bg-gray-400'
  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 bg-gray-100 rounded-full h-2">
        <div className={`h-2 rounded-full transition-all duration-500 ${color}`} style={{ width: `${value}%` }} />
      </div>
      <span className="text-sm font-semibold text-gray-700 w-10 text-right">{value}%</span>
    </div>
  )
}

function Metric({ label, value, sub, highlight }) {
  return (
    <div className={`p-3 rounded-lg ${highlight ? 'bg-brand-50 border border-brand-100' : 'bg-gray-50'}`}>
      <div className="text-xs text-gray-500 mb-0.5">{label}</div>
      <div className={`font-bold text-sm ${highlight ? 'text-brand-700' : 'text-gray-900'}`}>{value}</div>
      {sub && <div className="text-xs text-gray-400 mt-0.5">{sub}</div>}
    </div>
  )
}

export default function AIPanel({ analysis, loading }) {
  if (loading) {
    return (
      <div className="card p-5 space-y-4 animate-pulse">
        <div className="flex items-center gap-2 mb-4">
          <Bot size={18} className="text-brand-600" />
          <div className="h-4 skeleton w-32 rounded" />
        </div>
        <div className="h-10 skeleton rounded-lg w-28" />
        <div className="h-3 skeleton rounded w-full" />
        <div className="h-3 skeleton rounded w-5/6" />
        <div className="grid grid-cols-2 gap-2">
          {[...Array(6)].map((_, i) => <div key={i} className="h-14 skeleton rounded-lg" />)}
        </div>
      </div>
    )
  }

  if (!analysis) {
    return (
      <div className="card p-5 text-center text-gray-400 py-12">
        <Bot size={32} className="mx-auto mb-2 opacity-40" />
        <p className="text-sm">AI analysis will appear here</p>
      </div>
    )
  }

  const a = analysis
  const rrColor = a.risk_reward >= 2.5 ? 'text-emerald-600' : a.risk_reward >= 2 ? 'text-amber-600' : 'text-red-500'

  return (
    <div className="card p-5 space-y-4 animate-slide-up">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Bot size={16} className="text-brand-600" />
          <span className="font-semibold text-gray-700 text-sm">AI Analysis</span>
          {a.demo_mode && (
            <span className="text-xs bg-gray-100 text-gray-500 px-2 py-0.5 rounded-full">Demo</span>
          )}
        </div>
      </div>

      <div className="flex items-center gap-4">
        <VerdictBadge verdict={a.verdict} />
        <div className="flex-1">
          <div className="text-xs text-gray-500 mb-1">AI Confidence</div>
          <ConfidenceBar value={a.confidence} />
        </div>
      </div>

      {a.risk_warning && (
        <div className="flex items-start gap-2 bg-amber-50 border border-amber-200 rounded-lg p-3">
          <AlertTriangle size={15} className="text-amber-600 mt-0.5 shrink-0" />
          <p className="text-xs text-amber-800">{a.risk_warning}</p>
        </div>
      )}

      <p className="text-sm text-gray-600 leading-relaxed">{a.reasoning}</p>

      {(a.bull_case?.length > 0 || a.bear_case?.length > 0) && (
        <div className="grid grid-cols-2 gap-2">
          {a.bull_case?.length > 0 && (
            <div className="bg-emerald-50 border border-emerald-100 rounded-lg p-3">
              <div className="text-xs font-semibold text-emerald-700 uppercase tracking-wide mb-2">Bull Case</div>
              <ul className="space-y-1.5">
                {a.bull_case.map((r, i) => (
                  <li key={i} className="flex items-start gap-1.5 text-xs text-emerald-800 leading-snug">
                    <span className="mt-0.5 shrink-0">▲</span>{r}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {a.bear_case?.length > 0 && (
            <div className="bg-red-50 border border-red-100 rounded-lg p-3">
              <div className="text-xs font-semibold text-red-600 uppercase tracking-wide mb-2">Bear Case</div>
              <ul className="space-y-1.5">
                {a.bear_case.map((r, i) => (
                  <li key={i} className="flex items-start gap-1.5 text-xs text-red-700 leading-snug">
                    <span className="mt-0.5 shrink-0">▼</span>{r}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      <div className="border-t border-gray-100 pt-4">
        <div className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-3">Trade Setup</div>
        <div className="grid grid-cols-2 gap-2">
          <Metric label="Entry Price" value={`$${a.entry_price?.toFixed(2)}`} highlight />
          <Metric label="Stop Loss" value={`$${a.stop_loss?.toFixed(2)}`} sub="Exit if breached" />
          <Metric label="Price Target" value={`$${a.target?.toFixed(2)}`} sub="Take profit" />
          <Metric
            label="Risk / Reward"
            value={<span className={rrColor}>{a.risk_reward?.toFixed(1)}:1</span>}
            sub={a.risk_reward >= 2 ? '✓ Meets 2:1 minimum' : '✗ Below 2:1 minimum'}
          />
          <Metric
            label="Position Size"
            value={`${a.shares} shares`}
            sub="1% account risk ($100k)"
          />
          <Metric
            label="Dollar at Risk"
            value={`$${a.dollar_at_risk?.toFixed(2)}`}
            sub="Max loss this trade"
          />
        </div>
      </div>

      {a.technical_summary && (
        <div className="bg-gray-50 rounded-lg px-3 py-2">
          <div className="text-xs text-gray-500 mb-0.5">Technical Bias</div>
          <div className="text-sm text-gray-700 font-medium">{a.technical_summary}</div>
        </div>
      )}
    </div>
  )
}
