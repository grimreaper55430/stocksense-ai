import { useState, useMemo } from 'react'
import { useNavigate } from 'react-router-dom'
import { Search, RefreshCw, Filter, ChevronUp, ChevronDown } from 'lucide-react'
import api from '../utils/api'
import SmartMoneyBadge from '../components/SmartMoneyBadge'

const SECTORS = ['All', 'Technology', 'Healthcare', 'Financials', 'Consumer Discretionary', 'Consumer Staples', 'Energy', 'Industrials']
const SIGNALS = ['All', 'Breakout', 'Momentum', 'Oversold', 'Watch', 'Avoid']
const GAP_OPTIONS = ['All Gaps', 'Gap Up >1%', 'Gap Up >2%', 'Gap Down >1%', 'Gap Down >2%']
const RS_OPTIONS = ['Any RS', 'Outperforming Sector', 'Underperforming Sector']

function ScoreBar({ score }) {
  const safeScore = typeof score === 'number' && !Number.isNaN(score) ? score : 0
  const pct = (safeScore / 10) * 100
  const color = safeScore >= 7.5 ? 'bg-emerald-500' : safeScore >= 5.5 ? 'bg-amber-500' : 'bg-red-400'
  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 bg-gray-100 rounded-full h-1.5 w-16">
        <div className={`h-1.5 rounded-full ${color}`} style={{ width: `${pct}%` }} />
      </div>
      <span className="text-xs font-bold text-gray-700 w-6">{safeScore || '—'}</span>
    </div>
  )
}

function SignalPill({ signal }) {
  const map = {
    Breakout: 'bg-purple-50 text-purple-700 border-purple-200',
    Momentum: 'bg-brand-50 text-brand-700 border-brand-200',
    Oversold: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    Watch: 'bg-amber-50 text-amber-700 border-amber-200',
    Avoid: 'bg-red-50 text-red-600 border-red-200',
  }
  return (
    <span className={`text-xs font-semibold px-2 py-0.5 rounded-full border ${map[signal] || 'bg-gray-100 text-gray-500 border-gray-200'}`}>
      {signal}
    </span>
  )
}

export default function Scanner() {
  const navigate = useNavigate()
  const [stocks, setStocks] = useState([])
  const [loading, setLoading] = useState(false)
  const [manualTicker, setManualTicker] = useState('')
  const [manualLoading, setManualLoading] = useState(false)
  const [manualResult, setManualResult] = useState(null)
  const [manualError, setManualError] = useState('')
  const [scannedAt, setScannedAt] = useState(null)
  const [hasScanned, setHasScanned] = useState(false)
  const [banner, setBanner] = useState(null)
  const [sortKey, setSortKey] = useState('score')
  const [sortDir, setSortDir] = useState('desc')
  const [filters, setFilters] = useState({
    sector: 'All', signal: 'All', minScore: '',
    volumeSpike: false, gap: 'All Gaps', rs: 'Any RS',
  })

  const runScan = async () => {
    setLoading(true)
    try {
      const res = await api.get('/scanner/run', { timeout: 120000 })
      setStocks(res.data.stocks || [])
      setScannedAt(res.data.scanned_at)
      setBanner(res.data.banner || null)
      setHasScanned(true)
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }

  const handleManual = async (e) => {
    e.preventDefault()
    if (!manualTicker.trim()) return
    setManualLoading(true)
    setManualError('')
    setManualResult(null)
    try {
      const res = await api.get(`/scanner/manual/${manualTicker.trim()}`)
      setManualResult(res.data)
    } catch (err) {
      setManualError(err.message)
    } finally {
      setManualLoading(false)
    }
  }

  const handleSort = (key) => {
    if (sortKey === key) setSortDir(d => d === 'asc' ? 'desc' : 'asc')
    else { setSortKey(key); setSortDir('desc') }
  }

  const SortIcon = ({ col }) => {
    if (sortKey !== col) return <span className="w-3" />
    return sortDir === 'asc' ? <ChevronUp size={12} /> : <ChevronDown size={12} />
  }

  const filtered = useMemo(() => {
    let s = [...stocks]
    if (filters.sector !== 'All') s = s.filter(x => x.sector === filters.sector)
    if (filters.signal !== 'All') s = s.filter(x => x.signal === filters.signal)
    if (filters.minScore) s = s.filter(x => x.score >= parseFloat(filters.minScore))
    if (filters.volumeSpike) s = s.filter(x => (x.volume_ratio ?? 0) > 2.0)
    if (filters.gap === 'Gap Up >1%') s = s.filter(x => (x.gap_pct ?? 0) > 1)
    else if (filters.gap === 'Gap Up >2%') s = s.filter(x => (x.gap_pct ?? 0) > 2)
    else if (filters.gap === 'Gap Down >1%') s = s.filter(x => (x.gap_pct ?? 0) < -1)
    else if (filters.gap === 'Gap Down >2%') s = s.filter(x => (x.gap_pct ?? 0) < -2)
    if (filters.rs === 'Outperforming Sector') s = s.filter(x => (x.relative_strength_5d ?? 0) > 0)
    else if (filters.rs === 'Underperforming Sector') s = s.filter(x => (x.relative_strength_5d ?? 0) < 0)
    s.sort((a, b) => {
      const av = a[sortKey] ?? 0, bv = b[sortKey] ?? 0
      return sortDir === 'asc' ? av - bv : bv - av
    })
    return s
  }, [stocks, filters, sortKey, sortDir])

  const hasActiveFilters = filters.sector !== 'All' || filters.signal !== 'All' || filters.minScore ||
    filters.volumeSpike || filters.gap !== 'All Gaps' || filters.rs !== 'Any RS'

  return (
    <div className="space-y-5 animate-fade-in">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-gray-900">Stock Scanner</h1>
          {scannedAt && (
            <p className="text-xs text-gray-400 mt-0.5">
              Last scanned: {new Date(scannedAt).toLocaleTimeString()}
            </p>
          )}
        </div>
        <button onClick={runScan} disabled={loading} className="btn-primary flex items-center gap-2">
          <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
          {loading ? 'Scanning...' : 'Re-scan'}
        </button>
      </div>

      {banner && (
        <div className="bg-amber-50 border border-amber-200 text-amber-700 text-sm px-4 py-2.5 rounded-lg">
          {banner}
        </div>
      )}

      {/* Manual Ticker Input */}
      <div className="card p-4">
        <div className="text-sm font-semibold text-gray-700 mb-3 flex items-center gap-2">
          <Search size={14} className="text-brand-600" />
          Manual Ticker Analysis
        </div>
        <form onSubmit={handleManual} className="flex gap-2">
          <input
            value={manualTicker}
            onChange={e => { setManualTicker(e.target.value.toUpperCase()); setManualResult(null); setManualError('') }}
            placeholder="Enter any ticker (e.g. AAPL)"
            className="flex-1 border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
            maxLength={8}
          />
          <button type="submit" disabled={manualLoading || !manualTicker.trim()} className="btn-primary">
            {manualLoading ? 'Analyzing...' : 'Analyze'}
          </button>
        </form>
        {manualError && <p className="text-red-500 text-xs mt-2">{manualError}</p>}
        {manualResult && (
          <div className="mt-3 p-3 bg-brand-50 border border-brand-100 rounded-xl flex items-center justify-between animate-slide-up">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-full bg-brand-600 text-white flex items-center justify-center font-bold text-sm">
                {manualResult.score}
              </div>
              <div>
                <div className="font-bold text-gray-900">{manualResult.ticker}</div>
                <div className="text-xs text-gray-500">{manualResult.company}</div>
              </div>
              <SignalPill signal={manualResult.signal} />
            </div>
            <button onClick={() => navigate(`/analysis/${manualResult.ticker}`)} className="btn-primary text-xs">
              Full Analysis →
            </button>
          </div>
        )}
      </div>

      {/* Filters */}
      <div className="card p-4">
        <div className="flex items-center gap-2 mb-3">
          <Filter size={14} className="text-gray-500" />
          <span className="text-sm font-semibold text-gray-700">Filters</span>
          <span className="text-xs text-gray-400 ml-auto">{filtered.length} results</span>
        </div>
        <div className="flex flex-wrap gap-3">
          <div>
            <label className="text-xs text-gray-500 block mb-1">Sector</label>
            <select
              value={filters.sector}
              onChange={e => setFilters(f => ({ ...f, sector: e.target.value }))}
              className="text-sm border border-gray-300 rounded-lg px-2 py-1.5 focus:outline-none focus:ring-2 focus:ring-brand-500"
            >
              {SECTORS.map(s => <option key={s}>{s}</option>)}
            </select>
          </div>
          <div>
            <label className="text-xs text-gray-500 block mb-1">Signal</label>
            <select
              value={filters.signal}
              onChange={e => setFilters(f => ({ ...f, signal: e.target.value }))}
              className="text-sm border border-gray-300 rounded-lg px-2 py-1.5 focus:outline-none focus:ring-2 focus:ring-brand-500"
            >
              {SIGNALS.map(s => <option key={s}>{s}</option>)}
            </select>
          </div>
          <div>
            <label className="text-xs text-gray-500 block mb-1">Min Score</label>
            <input
              type="number"
              min="1" max="10" step="0.5"
              placeholder="e.g. 7"
              value={filters.minScore}
              onChange={e => setFilters(f => ({ ...f, minScore: e.target.value }))}
              className="text-sm border border-gray-300 rounded-lg px-2 py-1.5 w-20 focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
          </div>
          <div>
            <label className="text-xs text-gray-500 block mb-1">Gap</label>
            <select
              value={filters.gap}
              onChange={e => setFilters(f => ({ ...f, gap: e.target.value }))}
              className="text-sm border border-gray-300 rounded-lg px-2 py-1.5 focus:outline-none focus:ring-2 focus:ring-brand-500"
            >
              {GAP_OPTIONS.map(g => <option key={g}>{g}</option>)}
            </select>
          </div>
          <div>
            <label className="text-xs text-gray-500 block mb-1">Rel. Strength</label>
            <select
              value={filters.rs}
              onChange={e => setFilters(f => ({ ...f, rs: e.target.value }))}
              className="text-sm border border-gray-300 rounded-lg px-2 py-1.5 focus:outline-none focus:ring-2 focus:ring-brand-500"
            >
              {RS_OPTIONS.map(r => <option key={r}>{r}</option>)}
            </select>
          </div>
          <div>
            <label className="text-xs text-gray-500 block mb-1">Volume</label>
            <button
              onClick={() => setFilters(f => ({ ...f, volumeSpike: !f.volumeSpike }))}
              className={`text-sm px-3 py-1.5 rounded-lg border font-medium transition-colors ${
                filters.volumeSpike
                  ? 'bg-orange-500 text-white border-orange-500'
                  : 'bg-white text-gray-600 border-gray-300 hover:border-orange-400 hover:text-orange-600'
              }`}
            >
              Vol Spike
            </button>
          </div>
          {hasActiveFilters && (
            <button
              onClick={() => setFilters({ sector: 'All', signal: 'All', minScore: '', volumeSpike: false, gap: 'All Gaps', rs: 'Any RS' })}
              className="self-end text-xs text-gray-500 hover:text-red-500 underline"
            >
              Clear
            </button>
          )}
        </div>
      </div>

      {/* Results Table */}
      <div className="card overflow-hidden">
        {loading ? (
          <div className="p-6 space-y-2">
            <div className="text-center text-sm text-gray-500 pb-2">
              Scanning 460 stocks... please wait ~30 seconds
            </div>
            {[...Array(8)].map((_, i) => <div key={i} className="skeleton h-10 rounded-lg" />)}
          </div>
        ) : stocks.length === 0 && !hasScanned ? (
          <div className="text-center py-16 text-gray-400 text-sm">
            Click Re-scan to scan 460 stocks
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  {[
                    { key: 'score', label: 'Score' },
                    { key: 'ticker', label: 'Ticker' },
                    { key: 'price', label: 'Price' },
                    { key: 'change_pct', label: 'Change' },
                    { key: null, label: 'Signal' },
                    { key: 'rsi', label: 'RSI' },
                    { key: 'volume', label: 'Volume' },
                    { key: 'gap_pct', label: 'Gap %' },
                    { key: 'relative_strength_5d', label: 'Rel. Strength' },
                    { key: null, label: 'Vol Spike' },
                    { key: null, label: 'Smart Money' },
                    { key: null, label: '' },
                  ].map(({ key, label }) => (
                    <th
                      key={label}
                      onClick={() => key && handleSort(key)}
                      className={`${key === 'price' ? 'text-right' : 'text-left'} px-4 py-3 text-xs font-semibold text-gray-500 uppercase tracking-wide ${key ? 'cursor-pointer hover:text-gray-900' : ''}`}
                    >
                      <span className={`flex items-center gap-1 ${key === 'price' ? 'justify-end' : ''}`}>
                        {label}
                        {key && <SortIcon col={key} />}
                      </span>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-50">
                {filtered.map(stock => (
                  <tr
                    key={stock.ticker}
                    className="hover:bg-gray-50 transition-colors cursor-pointer"
                    onClick={() => navigate(`/analysis/${stock.ticker}`)}
                  >
                    <td className="px-4 py-3">
                      <ScoreBar score={stock.score} />
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-bold text-gray-900">{stock.ticker}</div>
                      <div className="text-xs text-gray-400 truncate max-w-[140px]">{stock.company}</div>
                    </td>
                    <td className="px-4 py-3 font-medium text-gray-800 text-right tabular-nums">
                      {stock.price == null ? '—' : `$${Number(stock.price).toFixed(2)}`}
                    </td>
                    <td className={`px-4 py-3 font-semibold ${stock.change_pct >= 0 ? 'text-up' : 'text-down'}`}>
                      {stock.change_pct >= 0 ? '+' : ''}{stock.change_pct?.toFixed(2)}%
                    </td>
                    <td className="px-4 py-3">
                      <SignalPill signal={stock.signal} />
                    </td>
                    <td className={`px-4 py-3 font-medium ${stock.rsi < 35 ? 'text-emerald-600' : stock.rsi > 70 ? 'text-red-500' : 'text-gray-700'}`}>
                      {stock.rsi?.toFixed(1)}
                    </td>
                    <td className="px-4 py-3 text-gray-600 text-xs">
                      {stock.volume >= 1_000_000
                        ? `${(stock.volume / 1_000_000).toFixed(1)}M`
                        : `${(stock.volume / 1_000).toFixed(0)}K`}
                    </td>
                    <td className={`px-4 py-3 font-semibold ${(stock.gap_pct ?? 0) >= 0 ? 'text-emerald-600' : 'text-red-500'}`}>
                      {(stock.gap_pct ?? 0) >= 0 ? '+' : ''}{(stock.gap_pct ?? 0).toFixed(2)}%
                    </td>
                    <td className={`px-4 py-3 font-semibold ${(stock.relative_strength_5d ?? 0) >= 0 ? 'text-emerald-600' : 'text-red-500'}`}>
                      {(stock.relative_strength_5d ?? 0) >= 0 ? '+' : ''}{(stock.relative_strength_5d ?? 0).toFixed(2)}%
                    </td>
                    <td className="px-4 py-3">
                      {(stock.volume_ratio ?? 0) > 2.0 && (
                        <span className="text-xs font-bold px-1.5 py-0.5 rounded bg-orange-100 text-orange-600 border border-orange-200 whitespace-nowrap">
                          VOL SPIKE
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <SmartMoneyBadge smartMoney={stock.smart_money} />
                    </td>
                    <td className="px-4 py-3">
                      <button
                        onClick={e => { e.stopPropagation(); navigate(`/analysis/${stock.ticker}`) }}
                        className="text-xs text-brand-600 hover:text-brand-800 font-medium whitespace-nowrap"
                      >
                        Analyze →
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {filtered.length === 0 && (
              <div className="text-center py-12 text-gray-400 text-sm">
                No stocks match your filters.
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
