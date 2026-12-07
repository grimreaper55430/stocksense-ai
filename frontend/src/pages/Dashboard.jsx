import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { TrendingUp, TrendingDown, Activity, DollarSign, Percent, Trophy, AlertTriangle, ShieldAlert, ShieldCheck } from 'lucide-react'
import api from '../utils/api'

const REGIME_STYLES = {
  BULL: {
    wrap: 'bg-emerald-50 border-emerald-200 text-emerald-800',
    icon: ShieldCheck,
    headline: (r) => `Bull Market — SPY is ${Math.abs(r.distance_pct).toFixed(1)}% above its 200-day average. Conditions favor buying.`,
  },
  BEAR: {
    wrap: 'bg-red-50 border-red-200 text-red-800',
    icon: ShieldAlert,
    headline: (r) => `Bear Market — SPY is ${Math.abs(r.distance_pct).toFixed(1)}% below its 200-day average. Avoid new long positions.`,
  },
  CAUTION: {
    wrap: 'bg-amber-50 border-amber-200 text-amber-800',
    icon: AlertTriangle,
    headline: (r) => `Caution — SPY is near its 200-day average (${r.distance_pct >= 0 ? '+' : ''}${r.distance_pct.toFixed(1)}%). Trade smaller and be selective.`,
  },
}

function RegimeBanner({ regime, loading, error }) {
  if (loading) return <div className="skeleton h-16 rounded-xl" />
  if (error || !regime) return null

  const style = REGIME_STYLES[regime.regime]
  if (!style) return null
  const Icon = style.icon

  return (
    <div className={`card border px-4 py-3 flex items-start gap-3 ${style.wrap}`}>
      <Icon size={20} className="shrink-0 mt-0.5" />
      <div className="min-w-0">
        <div className="font-semibold text-sm">{style.headline(regime)}</div>
        <div className="text-xs opacity-75 mt-0.5">
          SPY ${regime.spy_price?.toFixed(2)} · 200-day SMA ${regime.sma_200?.toFixed(2)}
        </div>
      </div>
    </div>
  )
}

function IndexCard({ name, price, change_pct, loading }) {
  const isUp = change_pct >= 0
  if (loading) return <div className="skeleton h-14 rounded-xl flex-1" />
  return (
    <div className="flex-1 min-w-0 card px-4 py-3 flex items-center justify-between">
      <div>
        <div className="text-xs text-gray-500 font-medium">{name}</div>
        <div className="font-bold text-gray-900 text-base">{price?.toLocaleString()}</div>
      </div>
      <div className={`flex items-center gap-1 text-sm font-semibold ${isUp ? 'text-up' : 'text-down'}`}>
        {isUp ? <TrendingUp size={14} /> : <TrendingDown size={14} />}
        {isUp ? '+' : ''}{change_pct?.toFixed(2)}%
      </div>
    </div>
  )
}

function StatCard({ icon: Icon, label, value, sub, color = 'text-gray-900' }) {
  return (
    <div className="stat-card">
      <div className="flex items-center gap-2 text-gray-400 mb-1">
        <Icon size={15} />
        <span className="text-xs font-medium text-gray-500">{label}</span>
      </div>
      <div className={`text-2xl font-bold ${color}`}>{value}</div>
      {sub && <div className="text-xs text-gray-400">{sub}</div>}
    </div>
  )
}

function getPickReason(p) {
  const parts = []
  if (p.volume_ratio >= 2.5) parts.push('Volume surge')
  else if (p.volume_ratio >= 1.5) parts.push('Volume above avg')
  if (p.rsi < 35) parts.push('RSI oversold')
  else if (p.rsi >= 35 && p.rsi <= 65) parts.push('RSI healthy')
  else if (p.rsi > 75) parts.push('RSI extended')
  if (p.momentum_5d > 5) parts.push('Strong momentum')
  else if (p.momentum_5d > 1) parts.push('Positive momentum')
  else if (p.momentum_5d < -2) parts.push('Negative momentum')
  return parts.length ? parts.join(' + ') : 'High score setup'
}

function SignalBadge({ signal }) {
  const map = {
    Breakout: 'bg-purple-50 text-purple-700 border-purple-200',
    Momentum: 'bg-brand-50 text-brand-700 border-brand-200',
    Oversold: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    Watch: 'bg-amber-50 text-amber-700 border-amber-200',
    Avoid: 'bg-red-50 text-red-600 border-red-200',
  }
  return (
    <span className={`text-xs font-semibold px-2 py-0.5 rounded-full border ${map[signal] || 'bg-gray-50 text-gray-500 border-gray-200'}`}>
      {signal}
    </span>
  )
}

export default function Dashboard() {
  const navigate = useNavigate()
  const [market, setMarket] = useState(null)
  const [picks, setPicks] = useState([])
  const [trades, setTrades] = useState([])
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)
  const [regime, setRegime] = useState(null)
  const [regimeLoading, setRegimeLoading] = useState(true)
  const [regimeError, setRegimeError] = useState(false)

  useEffect(() => {
    Promise.all([
      api.get('/dashboard/overview'),
      api.get('/dashboard/picks'),
      api.get('/journal'),
      api.get('/journal/stats'),
    ]).then(([mkt, pks, tr, st]) => {
      setMarket(mkt.data)
      setPicks(pks.data.picks)
      setTrades(tr.data.filter(t => t.status === 'open').slice(0, 5))
      setStats(st.data)
    }).catch(console.error)
      .finally(() => setLoading(false))

    api.get('/market/regime')
      .then(res => setRegime(res.data))
      .catch(() => setRegimeError(true))
      .finally(() => setRegimeLoading(false))
  }, [])

  const portfolioValue = trades.reduce((acc, t) => acc + t.entry_price * t.shares, 0)
  const totalPnl = trades.reduce((acc, t) => acc + (t.pnl || 0), 0)

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Market Regime Banner */}
      <RegimeBanner regime={regime} loading={regimeLoading} error={regimeError} />

      {/* Market Indices Bar */}
      <div className="flex gap-3 flex-wrap">
        {loading
          ? [1, 2, 3, 4].map(i => <div key={i} className="skeleton h-14 rounded-xl flex-1 min-w-[120px]" />)
          : market && (
            <>
              <IndexCard {...market.sp500} />
              <IndexCard {...market.nasdaq} />
              <IndexCard {...market.dow} />
              <div className="flex-1 min-w-0 card px-4 py-3 flex items-center justify-between">
                <div>
                  <div className="text-xs text-gray-500 font-medium">VIX</div>
                  <div className="font-bold text-gray-900 text-base">{market.vix?.price?.toFixed(2)}</div>
                </div>
                <div className="text-xs text-gray-500">Fear Index</div>
              </div>
            </>
          )
        }
      </div>

      {/* Portfolio Stats */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <StatCard icon={DollarSign} label="Open Exposure" value={`$${portfolioValue.toFixed(0).replace(/\B(?=(\d{3})+(?!\d))/g, ',')}`} sub="Sum of open positions" />
        <StatCard
          icon={Activity}
          label="Unrealized P&L"
          value={`${totalPnl >= 0 ? '+' : ''}$${totalPnl.toFixed(2)}`}
          color={totalPnl >= 0 ? 'text-emerald-600' : 'text-red-500'}
        />
        <StatCard icon={Percent} label="Win Rate" value={stats ? `${stats.win_rate}%` : '—'} sub={`${stats?.closed_trades ?? 0} closed trades`} />
        <StatCard icon={Trophy} label="Avg R:R" value={stats?.avg_rr ? `${stats.avg_rr}:1` : '—'} sub="Risk/reward ratio" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
        {/* AI Top Picks */}
        <div className="lg:col-span-2 card p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-semibold text-gray-900">AI Top Picks Today</h2>
            <button onClick={() => navigate('/scanner')} className="text-xs text-brand-600 hover:underline">
              Full Scanner →
            </button>
          </div>
          <div className="space-y-2">
            {loading
              ? [1, 2, 3, 4, 5].map(i => <div key={i} className="skeleton h-12 rounded-lg" />)
              : picks.map((p, i) => (
                <button
                  key={p.ticker}
                  onClick={() => navigate(`/analysis/${p.ticker}`)}
                  className="w-full flex items-center gap-3 p-3 hover:bg-gray-50 rounded-xl transition-colors group text-left"
                >
                  <div className="text-gray-400 text-xs font-bold w-4">{i + 1}</div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-gray-900 group-hover:text-brand-600 transition-colors">{p.ticker}</span>
                      <SignalBadge signal={p.signal} />
                    </div>
                    <div className="text-xs text-gray-500 truncate">{p.company}</div>
                    <div className="text-xs text-gray-400 truncate mt-0.5">{getPickReason(p)}</div>
                  </div>
                  <div className="text-right shrink-0">
                    <div className="text-sm font-bold text-gray-900">${p.price?.toFixed(2)}</div>
                    <div className={`text-xs font-medium ${p.change_pct >= 0 ? 'text-up' : 'text-down'}`}>
                      {p.change_pct >= 0 ? '+' : ''}{p.change_pct?.toFixed(2)}%
                    </div>
                  </div>
                  <div className="shrink-0">
                    <div className="w-8 h-8 rounded-full bg-brand-50 border border-brand-200 flex items-center justify-center text-brand-700 font-bold text-sm">
                      {p.score}
                    </div>
                  </div>
                </button>
              ))
            }
          </div>
        </div>

        {/* Open Trades */}
        <div className="lg:col-span-3 card p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-semibold text-gray-900">My Open Trades</h2>
            <button onClick={() => navigate('/journal')} className="text-xs text-brand-600 hover:underline">
              Full Journal →
            </button>
          </div>
          {loading ? (
            <div className="space-y-2">
              {[1, 2, 3].map(i => <div key={i} className="skeleton h-10 rounded-lg" />)}
            </div>
          ) : trades.length === 0 ? (
            <div className="text-center py-12 text-gray-400">
              <Activity size={28} className="mx-auto mb-2 opacity-40" />
              <p className="text-sm">No open trades yet.</p>
              <button onClick={() => navigate('/scanner')} className="mt-2 text-brand-600 text-sm hover:underline">
                Find a trade →
              </button>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-xs text-gray-500 border-b border-gray-100">
                    <th className="text-left pb-2 font-medium">Ticker</th>
                    <th className="text-right pb-2 font-medium">Entry</th>
                    <th className="text-right pb-2 font-medium">Current</th>
                    <th className="text-right pb-2 font-medium">Shares</th>
                    <th className="text-right pb-2 font-medium">P&L</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-50">
                  {trades.map(t => (
                    <tr key={t.id} className="hover:bg-gray-50 cursor-pointer" onClick={() => navigate(`/analysis/${t.ticker}`)}>
                      <td className="py-2.5">
                        <div className="font-bold text-gray-900">{t.ticker}</div>
                        <div className="text-xs text-gray-400">{t.company}</div>
                      </td>
                      <td className="py-2.5 text-right text-gray-600">${t.entry_price?.toFixed(2)}</td>
                      <td className="py-2.5 text-right text-gray-600">${t.current_price?.toFixed(2)}</td>
                      <td className="py-2.5 text-right text-gray-600">{t.shares}</td>
                      <td className={`py-2.5 text-right font-semibold ${t.pnl >= 0 ? 'text-up' : 'text-down'}`}>
                        {t.pnl >= 0 ? '+' : ''}${t.pnl?.toFixed(2)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
