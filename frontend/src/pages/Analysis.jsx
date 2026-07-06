import { useEffect, useState, useCallback, useRef } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import {
  Star, BookOpen, TrendingUp, TrendingDown, ArrowLeft,
  Newspaper, Activity, ChevronDown, Calendar,
} from 'lucide-react'
import Chart from '../components/Chart'
import AIPanel from '../components/AIPanel'
import TradeModal from '../components/TradeModal'
import PositionCalculator from '../components/PositionCalculator'
import api from '../utils/api'

// ─────────────────────────────────────────────────────────────────────────────
// Constants
// ─────────────────────────────────────────────────────────────────────────────
const TIME_INTERVALS = [
  { label: '1D', value: 'Today' },
  { label: '5D', value: '5D' },
  { label: '1M', value: '1M' },
  { label: '3M', value: '3M' },
  { label: '6M', value: '6M' },
  { label: '1Y', value: '1Y' },
  { label: '2Y', value: '2Y' },
  { label: '5Y', value: '5Y' },
  { label: 'Max', value: 'Max' },
]

const AGG_OPTIONS = [
  '1min', '2min', '5min', '10min', '15min', '30min',
  '1H', '2H', '4H', '1D', '2D', '3D', '1W', '1M',
]

const AGG_DEFAULT_MAP = {
  Today: '5min', '5D': '15min', '1M': '1H', '3M': '4H',
  '6M': '1D', '1Y': '1W', '2Y': '1W', '5Y': '1W', Max: '1W',
}

const INTRADAY_AGGS = new Set(['1min', '2min', '5min', '10min', '15min', '30min', '1H', '2H', '4H'])

// ─────────────────────────────────────────────────────────────────────────────
// Sub-components
// ─────────────────────────────────────────────────────────────────────────────
function SentimentDot({ sentiment }) {
  const c = sentiment === 'bullish' ? 'bg-emerald-500'
    : sentiment === 'bearish' ? 'bg-red-500' : 'bg-gray-400'
  return <span className={`inline-block w-2 h-2 rounded-full shrink-0 ${c}`} />
}

function PatternBadge({ patterns }) {
  if (!patterns || patterns.length === 0) return null
  const p = patterns[0]
  const color = p.type === 'bullish' ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
    : p.type === 'bearish' ? 'bg-red-50 text-red-600 border-red-200'
    : 'bg-gray-100 text-gray-600 border-gray-200'
  return (
    <div className={`inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-full border ${color}`}>
      <span>{p.type === 'bullish' ? '▲' : p.type === 'bearish' ? '▼' : '◆'}</span>
      {p.pattern}
      {patterns.length > 1 && <span className="opacity-60">+{patterns.length - 1}</span>}
    </div>
  )
}

function TechRow({ label, value, signal }) {
  const sigColor = {
    Bullish: 'text-emerald-600', Bearish: 'text-red-500',
    Neutral: 'text-gray-400', Oversold: 'text-emerald-600',
    Overbought: 'text-red-500', Above: 'text-emerald-600',
    Below: 'text-red-500', At: 'text-gray-400',
    High: 'text-emerald-600', Low: 'text-amber-500', Normal: 'text-gray-400',
    Accumulation: 'text-emerald-600', Distribution: 'text-red-500',
    Strong: 'text-emerald-600', Developing: 'text-amber-500', Weak: 'text-gray-400',
    'Near Upper': 'text-red-400', 'Near Lower': 'text-emerald-600', Middle: 'text-gray-400',
  }[signal] || 'text-gray-500'

  return (
    <div className="flex items-center justify-between py-2 border-b border-gray-50 last:border-0">
      <span className="text-sm text-gray-600">{label}</span>
      <div className="flex items-center gap-2 text-right">
        <span className="text-sm font-semibold text-gray-900">{value}</span>
        {signal && <span className={`text-xs font-medium ${sigColor}`}>{signal}</span>}
      </div>
    </div>
  )
}

// ─────────────────────────────────────────────────────────────────────────────
// Main Page
// ─────────────────────────────────────────────────────────────────────────────
export default function Analysis() {
  const { ticker } = useParams()
  const navigate = useNavigate()

  // Chart state
  const [interval, setInterval] = useState('1Y')
  const [aggregation, setAggregation] = useState('1W')
  const [aggSlider, setAggSlider] = useState(AGG_OPTIONS.indexOf('1W'))
  const [fromDate, setFromDate] = useState('')
  const [toDate, setToDate] = useState('')
  const [showCustom, setShowCustom] = useState(false)
  const [chartData, setChartData] = useState([])
  const [overviewData, setOverviewData] = useState([])
  const [timeFormat, setTimeFormat] = useState('date')
  const [chartLoading, setChartLoading] = useState(true)

  // Analysis state
  const [analysis, setAnalysis] = useState(null)
  const [technicals, setTechnicals] = useState(null)
  const [news, setNews] = useState([])
  const [loading, setLoading] = useState(true)
  const [aiLoading, setAiLoading] = useState(true)

  // User settings (synced from PositionCalculator)
  const [accountSize, setAccountSize] = useState(100_000)
  const [riskPct, setRiskPct] = useState(1.0)

  // UI state
  const [showTradeModal, setShowTradeModal] = useState(false)
  const [watchlistMsg, setWatchlistMsg] = useState('')
  const [patternsForChart, setPatternsForChart] = useState([])

  // ── Interval change → auto-select aggregation
  const changeInterval = (newInterval) => {
    setInterval(newInterval)
    setShowCustom(false)
    setFromDate('')
    setToDate('')
    const defaultAgg = AGG_DEFAULT_MAP[newInterval] || '1D'
    setAggregation(defaultAgg)
    setAggSlider(AGG_OPTIONS.indexOf(defaultAgg))
  }

  // ── Aggregation change
  const changeAgg = (newAgg) => {
    setAggregation(newAgg)
    setAggSlider(AGG_OPTIONS.indexOf(newAgg))
  }

  // ── Fetch chart data
  const fetchChart = useCallback(() => {
    if (!ticker) return
    setChartLoading(true)
    const params = new URLSearchParams({ interval, aggregation })
    if (showCustom && fromDate && toDate) {
      params.set('from_date', fromDate)
      params.set('to_date', toDate)
    }
    api.get(`/analysis/${ticker.toUpperCase()}/chart?${params}`)
      .then(res => {
        setChartData(res.data.candles || [])
        setTimeFormat(res.data.time_format || 'date')
      })
      .catch(console.error)
      .finally(() => setChartLoading(false))
  }, [ticker, interval, aggregation, showCustom, fromDate, toDate])

  // ── Fetch overview (Max daily) for navigator
  useEffect(() => {
    if (!ticker) return
    api.get(`/analysis/${ticker.toUpperCase()}/chart/overview`)
      .then(res => setOverviewData(res.data.candles || []))
      .catch(console.error)
  }, [ticker])

  useEffect(() => { fetchChart() }, [fetchChart])

  // ── Fetch technicals, news, AI analysis
  useEffect(() => {
    if (!ticker) return
    const t = ticker.toUpperCase()
    setLoading(true)
    setAiLoading(true)

    Promise.all([
      api.get(`/analysis/${t}/technicals`),
      api.get(`/analysis/${t}/news`),
    ]).then(([tech, newsRes]) => {
      setTechnicals(tech.data)
      setNews(newsRes.data.news || [])
      setPatternsForChart(tech.data.patterns || [])
      setLoading(false)
    }).catch(console.error)

    api.get(`/analysis/${t}?account_size=${accountSize}&risk_pct=${riskPct}`)
      .then(res => setAnalysis(res.data.ai_analysis))
      .catch(console.error)
      .finally(() => setAiLoading(false))
  }, [ticker])

  // ── Re-fetch AI when risk settings change (debounced)
  const aiDebounce = useRef(null)
  useEffect(() => {
    if (!ticker) return
    clearTimeout(aiDebounce.current)
    aiDebounce.current = setTimeout(() => {
      setAiLoading(true)
      api.get(`/analysis/${ticker.toUpperCase()}?account_size=${accountSize}&risk_pct=${riskPct}`)
        .then(res => setAnalysis(res.data.ai_analysis))
        .catch(console.error)
        .finally(() => setAiLoading(false))
    }, 600)
    return () => clearTimeout(aiDebounce.current)
  }, [accountSize, riskPct])

  const handleSettingsChange = ({ accountSize: as, riskPct: rp }) => {
    setAccountSize(as)
    setRiskPct(rp)
  }

  const addToWatchlist = async () => {
    try {
      await api.post('/watchlist', { ticker: ticker?.toUpperCase(), company: technicals?.company || '' })
      setWatchlistMsg('Added to watchlist!')
    } catch (err) {
      setWatchlistMsg(err.message)
    }
    setTimeout(() => setWatchlistMsg(''), 3000)
  }

  const price = technicals?.current_price
  const changePct = technicals?.change_pct
  const isUp = (changePct ?? 0) >= 0
  const isIntraday = INTRADAY_AGGS.has(aggregation)

  const applyCustomRange = () => {
    if (fromDate && toDate) fetchChart()
  }

  return (
    <div className="space-y-4 animate-fade-in">
      {/* ── Header ── */}
      <div className="flex items-start justify-between flex-wrap gap-3">
        <div className="flex items-center gap-3">
          <button onClick={() => navigate(-1)} className="p-2 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded-lg transition-colors">
            <ArrowLeft size={18} />
          </button>
          <div>
            <div className="flex items-center gap-3 flex-wrap">
              <h1 className="text-2xl font-bold text-gray-900">{ticker?.toUpperCase()}</h1>
              {loading ? (
                <div className="flex items-center gap-2">
                  <div className="skeleton h-6 w-24 rounded" />
                  <div className="skeleton h-5 w-16 rounded" />
                </div>
              ) : (
                <>
                  <span className="text-xl font-bold text-gray-700">${price?.toFixed(2)}</span>
                  <span className={`flex items-center gap-1 text-sm font-semibold ${isUp ? 'text-up' : 'text-down'}`}>
                    {isUp ? <TrendingUp size={14} /> : <TrendingDown size={14} />}
                    {isUp ? '+' : ''}{changePct?.toFixed(2)}%
                  </span>
                  <PatternBadge patterns={patternsForChart} />
                </>
              )}
            </div>
            <p className="text-sm text-gray-500 mt-0.5">{technicals?.company || '...'}</p>
          </div>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          {watchlistMsg && (
            <span className="text-xs text-brand-600 bg-brand-50 px-3 py-1.5 rounded-full animate-fade-in">
              {watchlistMsg}
            </span>
          )}
          <button onClick={addToWatchlist} className="btn-secondary flex items-center gap-2">
            <Star size={14} /> Watchlist
          </button>
          <button onClick={() => setShowTradeModal(true)} className="btn-primary flex items-center gap-2">
            <BookOpen size={14} /> Log Trade
          </button>
        </div>
      </div>

      {/* ── Chart Panel ── */}
      <div className="card p-4">
        {/* Time interval bar */}
        <div className="flex items-center gap-2 mb-3 flex-wrap">
          <div className="flex gap-0.5 bg-gray-100 rounded-lg p-0.5">
            {TIME_INTERVALS.map(({ label, value }) => (
              <button
                key={value}
                onClick={() => changeInterval(value)}
                className={`px-2.5 py-1 rounded-md text-xs font-semibold transition-colors ${
                  interval === value && !showCustom
                    ? 'bg-white text-brand-600 shadow-sm'
                    : 'text-gray-500 hover:text-gray-800'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {/* Custom date range toggle */}
          <button
            onClick={() => setShowCustom(s => !s)}
            className={`flex items-center gap-1.5 text-xs font-medium px-2.5 py-1.5 rounded-lg border transition-colors ${
              showCustom ? 'border-brand-300 text-brand-600 bg-brand-50' : 'border-gray-300 text-gray-500 hover:border-gray-400'
            }`}
          >
            <Calendar size={12} />
            Custom
          </button>

          <div className="ml-auto flex items-center gap-2">
            {/* Aggregation slider */}
            <span className="text-xs text-gray-400">Candle:</span>
            <input
              type="range"
              min={0}
              max={AGG_OPTIONS.length - 1}
              value={aggSlider}
              onChange={e => {
                const idx = parseInt(e.target.value)
                setAggSlider(idx)
                changeAgg(AGG_OPTIONS[idx])
              }}
              className="w-24 h-1.5 appearance-none rounded-full cursor-pointer"
              style={{
                background: `linear-gradient(to right, #1a56db ${(aggSlider / (AGG_OPTIONS.length - 1)) * 100}%, #e5e7eb ${(aggSlider / (AGG_OPTIONS.length - 1)) * 100}%)`,
              }}
            />
            {/* Aggregation dropdown */}
            <div className="relative">
              <select
                value={aggregation}
                onChange={e => changeAgg(e.target.value)}
                className="text-xs border border-gray-300 rounded-lg pl-2 pr-6 py-1.5 appearance-none focus:outline-none focus:ring-2 focus:ring-brand-500 bg-white cursor-pointer"
              >
                {AGG_OPTIONS.map(a => <option key={a}>{a}</option>)}
              </select>
              <ChevronDown size={11} className="absolute right-1.5 top-1/2 -translate-y-1/2 text-gray-400 pointer-events-none" />
            </div>
          </div>
        </div>

        {/* Custom date range inputs */}
        {showCustom && (
          <div className="flex items-center gap-2 mb-3 p-3 bg-gray-50 rounded-lg animate-slide-up">
            <Calendar size={14} className="text-gray-400 shrink-0" />
            <div className="flex items-center gap-2 flex-wrap">
              <div className="flex items-center gap-1.5">
                <label className="text-xs text-gray-500">From</label>
                <input
                  type="date"
                  value={fromDate}
                  onChange={e => setFromDate(e.target.value)}
                  className="text-xs border border-gray-300 rounded-lg px-2 py-1.5 focus:outline-none focus:ring-2 focus:ring-brand-500"
                />
              </div>
              <div className="flex items-center gap-1.5">
                <label className="text-xs text-gray-500">To</label>
                <input
                  type="date"
                  value={toDate}
                  onChange={e => setToDate(e.target.value)}
                  className="text-xs border border-gray-300 rounded-lg px-2 py-1.5 focus:outline-none focus:ring-2 focus:ring-brand-500"
                />
              </div>
              <button
                onClick={applyCustomRange}
                disabled={!fromDate || !toDate}
                className="btn-primary text-xs px-3 py-1.5"
              >
                Apply
              </button>
            </div>
          </div>
        )}

        {/* Chart */}
        {chartLoading ? (
          <div>
            <div className="skeleton rounded-lg" style={{ height: 360 }} />
            <div className="skeleton rounded-lg mt-1" style={{ height: 68 }} />
          </div>
        ) : (
          <Chart
            data={chartData}
            overviewData={isIntraday ? null : overviewData}
            timeFormat={timeFormat}
          />
        )}
      </div>

      {/* ── AI Panel + Position Calculator ── */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <AIPanel analysis={analysis} loading={aiLoading} />
        <PositionCalculator
          entryPrice={analysis?.entry_price}
          stopLoss={analysis?.stop_loss}
          target={analysis?.target}
          onSettingsChange={handleSettingsChange}
        />
      </div>

      {/* ── Technical Indicators + News ── */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Technicals Panel */}
        <div className="card p-5">
          <div className="flex items-center gap-2 mb-4">
            <Activity size={16} className="text-brand-600" />
            <h2 className="font-semibold text-gray-700">Technical Indicators</h2>
          </div>

          {loading ? (
            <div className="space-y-2">
              {[...Array(12)].map((_, i) => <div key={i} className="skeleton h-8 rounded" />)}
            </div>
          ) : technicals ? (
            <div className="space-y-0">
              {/* ── Momentum & Trend ── */}
              <div className="text-xs font-semibold text-gray-400 uppercase tracking-wide pb-1 pt-1">
                Momentum & Trend
              </div>
              <TechRow label="RSI (14)" value={technicals.rsi?.toFixed(1)} signal={technicals.rsi_signal} />
              <TechRow
                label="MACD"
                value={`${technicals.macd_line?.toFixed(3)}`}
                signal={technicals.macd_bias}
              />
              <TechRow
                label="ADX"
                value={`${technicals.adx?.toFixed(1)} (+DI ${technicals.adx_plus_di} / -DI ${technicals.adx_minus_di})`}
                signal={technicals.adx_trend_strength}
              />
              <TechRow
                label="Stochastic %K / %D"
                value={`${technicals.stoch_k} / ${technicals.stoch_d}`}
                signal={technicals.stoch_signal}
              />

              {/* ── Volatility ── */}
              <div className="text-xs font-semibold text-gray-400 uppercase tracking-wide pb-1 pt-3">
                Volatility
              </div>
              <TechRow
                label="Bollinger Bands"
                value={`$${technicals.bb_upper} / $${technicals.bb_lower}`}
                signal={technicals.bb_signal}
              />
              <TechRow
                label="BB %B"
                value={`${(technicals.bb_pct_b * 100)?.toFixed(0)}%`}
                signal={technicals.bb_pct_b > 0.8 ? 'Near Upper' : technicals.bb_pct_b < 0.2 ? 'Near Lower' : 'Middle'}
              />
              <TechRow
                label="ATR (14)"
                value={`$${technicals.atr?.toFixed(2)}`}
                signal={technicals.atr_pct > 3 ? 'High Vol' : technicals.atr_pct < 1 ? 'Low Vol' : 'Normal'}
              />

              {/* ── Moving Averages ── */}
              <div className="text-xs font-semibold text-gray-400 uppercase tracking-wide pb-1 pt-3">
                Moving Averages
              </div>
              <TechRow label="20-day MA" value={`$${technicals.ma20?.toFixed(2)}`} signal={technicals.ma20_trend} />
              <TechRow label="50-day MA" value={`$${technicals.ma50?.toFixed(2)}`} signal={technicals.ma50_trend} />
              <TechRow label="200-day MA" value={`$${technicals.ma200?.toFixed(2)}`} signal={technicals.ma200_trend} />

              {/* ── Volume ── */}
              <div className="text-xs font-semibold text-gray-400 uppercase tracking-wide pb-1 pt-3">
                Volume
              </div>
              <TechRow label="Volume vs Avg" value={`${technicals.volume_ratio}x`} signal={technicals.volume_signal} />
              <TechRow label="OBV Trend" value={technicals.obv_trend} signal={technicals.obv_trend} />
              <TechRow label="5-Day Momentum" value={`${technicals.momentum_5d >= 0 ? '+' : ''}${technicals.momentum_5d?.toFixed(2)}%`} />

              {/* ── Patterns ── */}
              {technicals.patterns && technicals.patterns.length > 0 && (
                <>
                  <div className="text-xs font-semibold text-gray-400 uppercase tracking-wide pb-1 pt-3">
                    Candlestick Patterns
                  </div>
                  {technicals.patterns.map((p, i) => (
                    <div key={i} className={`flex items-start gap-2 py-2 border-b border-gray-50 last:border-0`}>
                      <span className={`text-xs font-bold mt-0.5 ${p.type === 'bullish' ? 'text-emerald-600' : p.type === 'bearish' ? 'text-red-500' : 'text-gray-400'}`}>
                        {p.type === 'bullish' ? '▲' : p.type === 'bearish' ? '▼' : '◆'}
                      </span>
                      <div>
                        <div className="text-sm font-semibold text-gray-800">{p.pattern}</div>
                        <div className="text-xs text-gray-500">{p.description}</div>
                      </div>
                    </div>
                  ))}
                </>
              )}
            </div>
          ) : null}
        </div>

        {/* News Panel */}
        <div className="card p-5">
          <div className="flex items-center gap-2 mb-4">
            <Newspaper size={16} className="text-brand-600" />
            <h2 className="font-semibold text-gray-700">Recent News</h2>
          </div>
          {loading ? (
            <div className="space-y-3">
              {[...Array(4)].map((_, i) => <div key={i} className="skeleton h-16 rounded-lg" />)}
            </div>
          ) : (
            <div className="space-y-3">
              {news.map((item, i) => (
                <div key={i} className="p-3 bg-gray-50 rounded-xl border border-gray-100">
                  <div className="flex items-start gap-2 mb-1">
                    <SentimentDot sentiment={item.sentiment} />
                    <p className="text-sm text-gray-800 leading-snug font-medium">{item.headline}</p>
                  </div>
                  <div className="flex items-center gap-2 mt-1.5 flex-wrap">
                    <span className={`text-xs font-semibold capitalize ${
                      item.sentiment === 'bullish' ? 'text-emerald-600'
                      : item.sentiment === 'bearish' ? 'text-red-500' : 'text-gray-500'
                    }`}>
                      {item.sentiment}
                    </span>
                    <span className="text-gray-300">·</span>
                    <span className="text-xs text-gray-400">{item.source}</span>
                    <span className="text-gray-300">·</span>
                    <span className="text-xs text-gray-400">{item.published}</span>
                  </div>
                  {item.insight && (
                    <p className="text-xs text-gray-500 mt-1.5 italic">{item.insight}</p>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {showTradeModal && (
        <TradeModal
          ticker={ticker?.toUpperCase()}
          company={technicals?.company || ticker?.toUpperCase()}
          analysis={analysis}
          technicals={technicals}
          riskPct={riskPct}
          onClose={() => setShowTradeModal(false)}
          onSuccess={() => navigate('/journal')}
        />
      )}
    </div>
  )
}
