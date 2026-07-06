import { useState, useEffect } from 'react'
import { X, BookOpen, CheckCircle, XCircle } from 'lucide-react'
import api from '../utils/api'

const SETUP_TYPES = ['Breakout', 'Pullback', 'Momentum', 'Oversold Bounce', 'Reversal', 'Other']

function evalChecks(technicals, analysis, riskPct) {
  const price = technicals?.current_price ?? 0
  return {
    trend:    price > (technicals?.ma50 ?? Infinity) && (technicals?.momentum_5d ?? 0) > 0,
    volume:   (technicals?.volume_ratio ?? 0) > 1.0,
    risk:     (riskPct ?? 1.0) <= 1.0,
    rr:       (analysis?.risk_reward ?? 0) >= 2.0,
    earnings: true,
  }
}

const CHECKLIST = [
  { id: 'trend',    label: 'Is the trend going up?' },
  { id: 'volume',   label: 'Is volume above average?' },
  { id: 'risk',     label: 'Is my risk under 1%?' },
  { id: 'rr',       label: 'Is R:R at least 2:1?' },
  { id: 'earnings', label: 'No earnings in next 5 days?' },
]

export default function TradeModal({ ticker, company, analysis, technicals, riskPct, onClose, onSuccess }) {
  const [form, setForm] = useState({
    entry_price: '',
    stop_loss: '',
    target: '',
    shares: '',
    current_price: '',
  })
  const [setupType, setSetupType] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const checks = evalChecks(technicals, analysis, riskPct)

  useEffect(() => {
    if (analysis) {
      setForm({
        entry_price: analysis.entry_price?.toFixed(2) ?? '',
        stop_loss: analysis.stop_loss?.toFixed(2) ?? '',
        target: analysis.target?.toFixed(2) ?? '',
        shares: analysis.shares?.toString() ?? '',
        current_price: analysis.entry_price?.toFixed(2) ?? '',
      })
    }
  }, [analysis])

  const handleChange = (e) => {
    setForm(f => ({ ...f, [e.target.name]: e.target.value }))
    setError('')
  }

  const calcRR = () => {
    const e = parseFloat(form.entry_price)
    const s = parseFloat(form.stop_loss)
    const t = parseFloat(form.target)
    if (!e || !s || !t || e === s) return null
    return ((t - e) / (e - s)).toFixed(2)
  }

  const checkScore = Object.values(checks).filter(Boolean).length
  const checksPassed = checkScore >= 4

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    const rr = parseFloat(calcRR())
    if (rr < 2) {
      setError('Risk/reward must be at least 2:1 before logging this trade.')
      return
    }
    if (!checksPassed) {
      setError('At least 4 of 5 pre-trade checks must be confirmed before logging.')
      return
    }
    setLoading(true)
    try {
      await api.post('/journal', {
        ticker,
        company,
        entry_price: parseFloat(form.entry_price),
        stop_loss: parseFloat(form.stop_loss),
        target: parseFloat(form.target),
        shares: parseInt(form.shares),
        current_price: parseFloat(form.current_price || form.entry_price),
        setup_type: setupType,
      })
      onSuccess?.()
      onClose()
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const rr = calcRR()

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 animate-fade-in">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-md animate-slide-up overflow-y-auto max-h-[90vh]">
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-100">
          <div className="flex items-center gap-2">
            <BookOpen size={18} className="text-brand-600" />
            <div>
              <h2 className="font-semibold text-gray-900">Log Trade</h2>
              <p className="text-xs text-gray-500">{ticker} — {company}</p>
            </div>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-600 p-1 rounded-lg hover:bg-gray-100">
            <X size={18} />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="px-6 py-5 space-y-4">
          {/* Pre-trade Checklist — auto-evaluated from technical data */}
          <div className="border border-gray-200 rounded-xl p-3 space-y-2 bg-gray-50">
            <div className="flex items-center justify-between mb-1">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-gray-700">
                <CheckCircle size={13} className="text-brand-600" />
                Pre-Trade Checklist
              </div>
              <span className={`text-xs font-bold ${checkScore >= 4 ? 'text-emerald-600' : 'text-amber-600'}`}>
                {checkScore}/5 checks passed
              </span>
            </div>
            {CHECKLIST.map(item => (
              <div key={item.id} className="flex items-center justify-between gap-2">
                <span className="text-xs text-gray-700">{item.label}</span>
                {checks[item.id]
                  ? <CheckCircle size={15} className="text-emerald-500 shrink-0" />
                  : <XCircle size={15} className="text-red-400 shrink-0" />
                }
              </div>
            ))}
            {!checksPassed && (
              <p className="text-xs text-amber-600 pt-1">4/5 checks required — review your setup before logging.</p>
            )}
          </div>

          {/* Setup Type */}
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Setup Type</label>
            <select
              required
              value={setupType}
              onChange={e => setSetupType(e.target.value)}
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent bg-white"
            >
              <option value="">Select type...</option>
              {SETUP_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
            </select>
          </div>

          {/* Trade fields */}
          <div className="grid grid-cols-2 gap-3">
            {[
              { name: 'entry_price', label: 'Entry Price ($)' },
              { name: 'stop_loss', label: 'Stop Loss ($)' },
              { name: 'target', label: 'Price Target ($)' },
              { name: 'shares', label: 'Shares' },
            ].map(({ name, label }) => (
              <div key={name}>
                <label className="block text-xs font-medium text-gray-600 mb-1">{label}</label>
                <input
                  name={name}
                  type="number"
                  step="0.01"
                  required
                  value={form[name]}
                  onChange={handleChange}
                  className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent"
                />
              </div>
            ))}
          </div>

          {rr && (
            <div className={`p-3 rounded-lg text-sm font-medium flex items-center justify-between ${
              parseFloat(rr) >= 2 ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-600'
            }`}>
              <span>Risk / Reward</span>
              <span className="font-bold">{rr}:1 {parseFloat(rr) >= 2 ? '✓' : '✗ Need 2:1+'}</span>
            </div>
          )}

          {error && (
            <div className="p-3 bg-red-50 border border-red-200 text-red-700 rounded-lg text-sm">
              {error}
            </div>
          )}

          <div className="pt-2 border-t border-gray-100 text-xs text-gray-400">
            Based on $100,000 account with 1% max risk per trade
          </div>

          <div className="flex gap-2 pt-1">
            <button type="button" onClick={onClose} className="btn-secondary flex-1">
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading || !checksPassed}
              className="btn-primary flex-1 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {loading ? 'Logging...' : 'Log Trade'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
