import { useEffect, useState } from 'react'
import { BookOpen, Trophy, TrendingDown, X, Bot, AlertTriangle, Trash2 } from 'lucide-react'
import api from '../utils/api'
import NewsPanel from '../components/NewsPanel'

function StatBadge({ label, value, color = 'text-gray-900' }) {
  return (
    <div className="stat-card">
      <div className="text-xs text-gray-500">{label}</div>
      <div className={`text-xl font-bold mt-1 ${color}`}>{value}</div>
    </div>
  )
}

function CloseModal({ trade, onClose, onClosed }) {
  const [closePrice, setClosePrice] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleClose = async (e) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    try {
      const res = await api.put(`/journal/${trade.id}/close`, { close_price: parseFloat(closePrice) })
      onClosed(trade.id, res.data.pnl, parseFloat(closePrice))
      onClose()
    } catch (err) {
      setError(err.message)
      setLoading(false)
    }
  }

  const pnlPreview = closePrice
    ? ((parseFloat(closePrice) - trade.entry_price) * trade.shares).toFixed(2)
    : null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 animate-fade-in">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-sm animate-slide-up">
        <div className="flex items-center justify-between px-5 py-4 border-b border-gray-100">
          <div>
            <h2 className="font-semibold text-gray-900">Close Trade</h2>
            <p className="text-xs text-gray-500">{trade.ticker} — {trade.company}</p>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-600"><X size={18} /></button>
        </div>
        <form onSubmit={handleClose} className="px-5 py-4 space-y-4">
          <div className="grid grid-cols-2 gap-3 text-sm bg-gray-50 rounded-lg p-3">
            <div>
              <div className="text-xs text-gray-500">Entry</div>
              <div className="font-semibold">${trade.entry_price.toFixed(2)}</div>
            </div>
            <div>
              <div className="text-xs text-gray-500">Shares</div>
              <div className="font-semibold">{trade.shares}</div>
            </div>
          </div>

          <div>
            <label className="text-xs font-medium text-gray-600 block mb-1">Close Price ($)</label>
            <input
              type="number"
              step="0.01"
              required
              value={closePrice}
              onChange={e => setClosePrice(e.target.value)}
              placeholder="Enter exit price"
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
          </div>

          {pnlPreview && (
            <div className={`p-3 rounded-lg text-center font-bold ${parseFloat(pnlPreview) >= 0 ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-600'}`}>
              P&L: {parseFloat(pnlPreview) >= 0 ? '+' : ''}${pnlPreview}
            </div>
          )}

          {error && <p className="text-red-500 text-xs">{error}</p>}

          <div className="flex gap-2">
            <button type="button" onClick={onClose} className="btn-secondary flex-1">Cancel</button>
            <button type="submit" disabled={loading} className="btn-primary flex-1">
              {loading ? 'Closing...' : 'Close Trade'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

function DeleteModal({ trade, onClose, onDeleted }) {
  const [loading, setLoading] = useState(false)

  const handleDelete = async () => {
    setLoading(true)
    try {
      await api.delete(`/journal/${trade.id}`)
      onDeleted(trade.id)
      onClose()
    } catch (err) {
      console.error(err)
      setLoading(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 animate-fade-in">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-sm animate-slide-up">
        <div className="flex items-center justify-between px-5 py-4 border-b border-gray-100">
          <div className="flex items-center gap-2">
            <Trash2 size={16} className="text-red-500" />
            <h2 className="font-semibold text-gray-900">Delete Trade</h2>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-600"><X size={18} /></button>
        </div>
        <div className="px-5 py-5 space-y-4">
          <p className="text-sm text-gray-700">
            Are you sure you want to permanently delete this trade? This cannot be undone.
          </p>
          <div className="bg-gray-50 rounded-lg px-3 py-2 text-sm">
            <span className="font-bold text-gray-900">{trade.ticker}</span>
            <span className="text-gray-500"> — {trade.company}</span>
          </div>
          <div className="flex gap-2">
            <button type="button" onClick={onClose} className="btn-secondary flex-1">Cancel</button>
            <button
              type="button"
              onClick={handleDelete}
              disabled={loading}
              className="flex-1 bg-red-600 hover:bg-red-700 text-white text-sm font-semibold px-4 py-2 rounded-lg transition-colors disabled:opacity-50"
            >
              {loading ? 'Deleting...' : 'Delete Forever'}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}

export default function Journal() {
  const [trades, setTrades] = useState([])
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)
  const [closingTrade, setClosingTrade] = useState(null)
  const [deletingTrade, setDeletingTrade] = useState(null)
  const [feedbackLoading, setFeedbackLoading] = useState(null)
  const [feedbackVisible, setFeedbackVisible] = useState(null)

  const fetchAll = () => {
    setLoading(true)
    Promise.all([api.get('/journal'), api.get('/journal/stats')])
      .then(([tr, st]) => {
        setTrades(tr.data)
        setStats(st.data)
      })
      .catch(console.error)
      .finally(() => setLoading(false))
  }

  useEffect(() => { fetchAll() }, [])

  const handleClosed = (id, pnl, closePrice) => {
    setTrades(prev => prev.map(t =>
      t.id === id ? { ...t, status: 'closed', pnl, current_price: closePrice, date_closed: new Date().toISOString() } : t
    ))
    fetchAll()
  }

  const handleDeleted = (id) => {
    setTrades(prev => prev.filter(t => t.id !== id))
    fetchAll()
  }

  const handleFeedback = async (trade) => {
    setFeedbackLoading(trade.id)
    try {
      const res = await api.post(`/journal/${trade.id}/feedback`)
      setTrades(prev => prev.map(t => t.id === trade.id ? { ...t, ai_feedback: res.data.feedback } : t))
      setFeedbackVisible(trade.id)
    } catch (err) {
      console.error(err)
    } finally {
      setFeedbackLoading(null)
    }
  }

  const today = new Date().toLocaleDateString()
  const todayClosedPnl = trades
    .filter(t => t.status === 'closed' && t.date_closed)
    .filter(t => new Date(t.date_closed).toLocaleDateString() === today)
    .reduce((sum, t) => sum + (t.pnl || 0), 0)
  const showLossLimit = todayClosedPnl < -2000

  return (
    <div className="space-y-5 animate-fade-in">
      <div className="flex items-center gap-2">
        <BookOpen size={20} className="text-brand-600" />
        <h1 className="text-xl font-bold text-gray-900">Trade Journal</h1>
      </div>

      {/* Daily loss limit banner */}
      {showLossLimit && (
        <div className="flex items-start gap-3 bg-red-50 border border-red-300 rounded-xl px-4 py-3">
          <AlertTriangle size={18} className="text-red-600 mt-0.5 shrink-0" />
          <div>
            <p className="text-sm font-semibold text-red-700">Daily loss limit reached — consider stopping for today to avoid revenge trading.</p>
            <p className="text-xs text-red-600 mt-0.5">Today's closed P&L: ${todayClosedPnl.toFixed(2)} (limit: −$2,000)</p>
          </div>
        </div>
      )}

      <NewsPanel />

      {/* Stats */}
      {stats && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <StatBadge label="Total Trades" value={stats.total_trades} />
          <StatBadge label="Win Rate" value={`${stats.win_rate}%`} color={stats.win_rate >= 50 ? 'text-emerald-600' : 'text-red-500'} />
          <StatBadge label="Avg R:R" value={`${stats.avg_rr}:1`} color={stats.avg_rr >= 2 ? 'text-emerald-600' : 'text-amber-600'} />
          <StatBadge
            label="Total P&L"
            value={`${stats.total_pnl >= 0 ? '+' : ''}$${stats.total_pnl?.toFixed(2)}`}
            color={stats.total_pnl >= 0 ? 'text-emerald-600' : 'text-red-500'}
          />
        </div>
      )}

      {/* Setup type breakdown */}
      {stats?.setup_breakdown?.length > 0 && (
        <div className="card px-4 py-3">
          <div className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-2">Win Rate by Setup Type</div>
          <div className="flex flex-wrap gap-x-4 gap-y-1">
            {stats.setup_breakdown.map(s => (
              <span key={s.setup} className="text-xs text-gray-600">
                <span className="font-semibold text-gray-800">{s.setup}</span>
                {': '}
                {s.trades} trade{s.trades !== 1 ? 's' : ''}
                {' '}
                <span className={s.win_rate >= 50 ? 'text-emerald-600 font-semibold' : 'text-red-500 font-semibold'}>
                  {s.win_rate}% win rate
                </span>
              </span>
            ))}
          </div>
        </div>
      )}

      {stats?.best_trade && (
        <div className="flex gap-3 flex-wrap">
          <div className="card px-4 py-3 flex items-center gap-3 text-sm flex-1 min-w-0">
            <Trophy size={15} className="text-emerald-500 shrink-0" />
            <span className="text-gray-600">Best trade:</span>
            <span className="font-bold text-gray-900">{stats.best_trade.ticker}</span>
            <span className="text-emerald-600 font-semibold">+${stats.best_trade.pnl?.toFixed(2)}</span>
          </div>
          {stats.worst_trade && (
            <div className="card px-4 py-3 flex items-center gap-3 text-sm flex-1 min-w-0">
              <TrendingDown size={15} className="text-red-500 shrink-0" />
              <span className="text-gray-600">Worst trade:</span>
              <span className="font-bold text-gray-900">{stats.worst_trade.ticker}</span>
              <span className="text-red-500 font-semibold">${stats.worst_trade.pnl?.toFixed(2)}</span>
            </div>
          )}
        </div>
      )}

      {/* Trades Table */}
      <div className="card overflow-hidden">
        {loading ? (
          <div className="p-6 space-y-2">
            {[...Array(5)].map((_, i) => <div key={i} className="skeleton h-12 rounded-lg" />)}
          </div>
        ) : trades.length === 0 ? (
          <div className="text-center py-16 text-gray-400">
            <BookOpen size={32} className="mx-auto mb-2 opacity-30" />
            <p className="text-sm">No trades logged yet.</p>
            <p className="text-xs mt-1">Use the "Log Trade" button on any Analysis page to record a paper trade.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  {['Date', 'Ticker', 'Setup', 'Entry', 'Stop', 'Target', 'Shares', 'Current', 'R:R', 'Status', 'P&L', 'R', 'Actions'].map(h => (
                    <th key={h} className="text-left px-4 py-3 text-xs font-semibold text-gray-500 uppercase tracking-wide whitespace-nowrap">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-50">
                {trades.map(trade => (
                  <>
                    <tr key={trade.id} className="hover:bg-gray-50 transition-colors">
                      <td className="px-4 py-3 text-xs text-gray-500 whitespace-nowrap">
                        {new Date(trade.date_opened).toLocaleDateString()}
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-bold text-gray-900">{trade.ticker}</div>
                        <div className="text-xs text-gray-400">{trade.company}</div>
                      </td>
                      <td className="px-4 py-3">
                        {trade.setup_type
                          ? <span className="text-xs bg-brand-50 text-brand-700 border border-brand-200 px-1.5 py-0.5 rounded-full font-medium whitespace-nowrap">{trade.setup_type}</span>
                          : <span className="text-xs text-gray-300">—</span>
                        }
                      </td>
                      <td className="px-4 py-3 text-gray-700 font-medium">${trade.entry_price?.toFixed(2)}</td>
                      <td className="px-4 py-3 text-red-500 text-xs">${trade.stop_loss?.toFixed(2)}</td>
                      <td className="px-4 py-3 text-emerald-600 text-xs">${trade.target?.toFixed(2)}</td>
                      <td className="px-4 py-3 text-gray-600">{trade.shares}</td>
                      <td className="px-4 py-3 text-gray-600">${trade.current_price?.toFixed(2)}</td>
                      <td className="px-4 py-3">
                        <span className={`text-xs font-medium ${trade.risk_reward >= 2 ? 'text-emerald-600' : 'text-amber-600'}`}>
                          {trade.risk_reward?.toFixed(1)}:1
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <span className={`inline-flex items-center gap-1 text-xs font-semibold px-2 py-0.5 rounded-full ${
                          trade.status === 'open'
                            ? 'bg-brand-50 text-brand-700 border border-brand-200'
                            : 'bg-gray-100 text-gray-500 border border-gray-200'
                        }`}>
                          {trade.status === 'open' ? '● Open' : '✓ Closed'}
                        </span>
                      </td>
                      <td className={`px-4 py-3 font-bold ${trade.pnl >= 0 ? 'text-emerald-600' : 'text-red-500'}`}>
                        {trade.pnl >= 0 ? '+' : ''}${trade.pnl?.toFixed(2)}
                      </td>
                      <td className="px-4 py-3">
                        {trade.r_multiple != null
                          ? <span className={`text-xs font-bold ${trade.r_multiple >= 0 ? 'text-emerald-600' : 'text-red-500'}`}>
                              {trade.r_multiple >= 0 ? '+' : ''}{trade.r_multiple}R
                            </span>
                          : <span className="text-xs text-gray-300">—</span>
                        }
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-1.5">
                          {trade.status === 'open' && (
                            <button
                              onClick={() => setClosingTrade(trade)}
                              className="text-xs text-gray-600 hover:text-gray-900 border border-gray-300 hover:border-gray-400 px-2 py-1 rounded-lg transition-colors whitespace-nowrap"
                            >
                              Close
                            </button>
                          )}
                          <button
                            onClick={() => {
                              if (feedbackVisible === trade.id) {
                                setFeedbackVisible(null)
                              } else if (trade.ai_feedback) {
                                setFeedbackVisible(trade.id)
                              } else {
                                handleFeedback(trade)
                              }
                            }}
                            disabled={feedbackLoading === trade.id}
                            className="text-xs text-brand-600 hover:text-brand-800 border border-brand-200 hover:border-brand-400 px-2 py-1 rounded-lg transition-colors flex items-center gap-1 whitespace-nowrap"
                          >
                            <Bot size={11} />
                            {feedbackLoading === trade.id ? '...' : 'AI Feedback'}
                          </button>
                          <button
                            onClick={() => setDeletingTrade(trade)}
                            className="text-xs text-red-500 hover:text-red-700 border border-red-200 hover:border-red-400 px-2 py-1 rounded-lg transition-colors flex items-center gap-1 whitespace-nowrap"
                            title="Delete trade"
                          >
                            <Trash2 size={11} />
                            Delete
                          </button>
                        </div>
                      </td>
                    </tr>
                    {feedbackVisible === trade.id && trade.ai_feedback && (
                      <tr key={`${trade.id}-feedback`} className="bg-brand-50">
                        <td colSpan={13} className="px-6 py-3">
                          <div className="flex items-start gap-2">
                            <Bot size={14} className="text-brand-600 mt-0.5 shrink-0" />
                            <div>
                              <div className="text-xs font-semibold text-brand-700 mb-1">AI Coaching Feedback</div>
                              <p className="text-xs text-gray-700 leading-relaxed whitespace-pre-line">{trade.ai_feedback}</p>
                            </div>
                            <button onClick={() => setFeedbackVisible(null)} className="text-gray-400 hover:text-gray-600 ml-auto">
                              <X size={14} />
                            </button>
                          </div>
                        </td>
                      </tr>
                    )}
                  </>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {closingTrade && (
        <CloseModal
          trade={closingTrade}
          onClose={() => setClosingTrade(null)}
          onClosed={handleClosed}
        />
      )}

      {deletingTrade && (
        <DeleteModal
          trade={deletingTrade}
          onClose={() => setDeletingTrade(null)}
          onDeleted={handleDeleted}
        />
      )}
    </div>
  )
}
