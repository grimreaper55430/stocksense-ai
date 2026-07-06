import { useState, useEffect, useCallback, useRef } from 'react'
import { Calculator, ChevronDown, ChevronUp, AlertTriangle } from 'lucide-react'
import api from '../utils/api'

function MetricBox({ label, value, sub, color = 'text-gray-900', bg = 'bg-gray-50' }) {
  return (
    <div className={`${bg} rounded-lg p-3`}>
      <div className="text-xs text-gray-500 mb-0.5">{label}</div>
      <div className={`font-bold text-sm ${color}`}>{value}</div>
      {sub && <div className="text-xs text-gray-400 mt-0.5">{sub}</div>}
    </div>
  )
}

export default function PositionCalculator({ entryPrice, stopLoss, target, onSettingsChange }) {
  const [open, setOpen] = useState(true)
  const [accountSize, setAccountSize] = useState(100_000)
  const [riskPct, setRiskPct] = useState(1.0)
  const [saved, setSaved] = useState(false)
  const saveTimer = useRef(null)

  // Load persisted settings on mount
  useEffect(() => {
    api.get('/settings')
      .then(res => {
        setAccountSize(res.data.account_size)
        setRiskPct(res.data.risk_pct)
      })
      .catch(() => {})
  }, [])

  // Notify parent when settings change (so AI panel can update)
  useEffect(() => {
    onSettingsChange?.({ accountSize, riskPct })
  }, [accountSize, riskPct])

  // Auto-save with debounce
  const autoSave = useCallback((size, pct) => {
    clearTimeout(saveTimer.current)
    saveTimer.current = setTimeout(() => {
      api.put('/settings', { account_size: size, risk_pct: pct })
        .then(() => { setSaved(true); setTimeout(() => setSaved(false), 2000) })
        .catch(() => {})
    }, 800)
  }, [])

  const handleAccountChange = (val) => {
    const v = Math.max(0, parseFloat(val) || 0)
    setAccountSize(v)
    autoSave(v, riskPct)
  }

  const handleRiskChange = (val) => {
    const v = Math.min(10, Math.max(0.1, parseFloat(val) || 0.1))
    setRiskPct(Math.round(v * 10) / 10)
    autoSave(accountSize, v)
  }

  // Calculations
  const entry = parseFloat(entryPrice) || 0
  const stop = parseFloat(stopLoss) || 0
  const tgt = parseFloat(target) || 0
  const dollarRisk = (accountSize * riskPct) / 100
  const riskPerShare = entry && stop && entry > stop ? entry - stop : null
  const shares = riskPerShare ? Math.max(1, Math.floor(dollarRisk / riskPerShare)) : null
  const positionValue = shares && entry ? shares * entry : null
  const pctDeployed = positionValue ? (positionValue / accountSize) * 100 : null
  const stopDistPct = entry && stop ? ((entry - stop) / entry) * 100 : null
  const targetGainPct = entry && tgt ? ((tgt - entry) / entry) * 100 : null
  const targetGainDollar = shares && entry && tgt ? shares * (tgt - entry) : null
  const rr = riskPerShare && tgt && entry ? (tgt - entry) / riskPerShare : null

  // Warning levels
  const warnYellow = riskPct > 2 && riskPct <= 3
  const warnRed = riskPct > 3
  const warnConcentration = pctDeployed && pctDeployed > 25

  return (
    <div className="card overflow-hidden">
      <button
        onClick={() => setOpen(o => !o)}
        className="w-full flex items-center justify-between px-5 py-4 hover:bg-gray-50 transition-colors"
      >
        <div className="flex items-center gap-2">
          <Calculator size={16} className="text-brand-600" />
          <span className="font-semibold text-gray-700 text-sm">Position Sizing Calculator</span>
          {saved && <span className="text-xs text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded-full">Saved</span>}
        </div>
        {open ? <ChevronUp size={16} className="text-gray-400" /> : <ChevronDown size={16} className="text-gray-400" />}
      </button>

      {open && (
        <div className="px-5 pb-5 space-y-4 border-t border-gray-100">
          {/* Warning banners */}
          {warnRed && (
            <div className="flex items-center gap-2 bg-red-50 border border-red-200 rounded-lg p-3 mt-3">
              <AlertTriangle size={14} className="text-red-500 shrink-0" />
              <p className="text-xs text-red-700 font-medium">
                High Risk — {riskPct}% exceeds recommended risk management guidelines. Reduce to 1–2%.
              </p>
            </div>
          )}
          {warnYellow && !warnRed && (
            <div className="flex items-center gap-2 bg-amber-50 border border-amber-200 rounded-lg p-3 mt-3">
              <AlertTriangle size={14} className="text-amber-600 shrink-0" />
              <p className="text-xs text-amber-800">Risk above 2% — consider reducing position size.</p>
            </div>
          )}
          {warnConcentration && (
            <div className="flex items-center gap-2 bg-amber-50 border border-amber-200 rounded-lg p-3 mt-3">
              <AlertTriangle size={14} className="text-amber-600 shrink-0" />
              <p className="text-xs text-amber-800">
                Concentration warning — this position is {pctDeployed?.toFixed(1)}% of your account.
              </p>
            </div>
          )}

          {/* Inputs */}
          <div className="grid grid-cols-2 gap-4 pt-3">
            <div>
              <label className="block text-xs font-medium text-gray-600 mb-1.5">Account Size ($)</label>
              <input
                type="number"
                min="1000"
                step="1000"
                value={accountSize}
                onChange={e => handleAccountChange(e.target.value)}
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-600 mb-1.5">
                Risk Per Trade
                <span className={`ml-2 font-bold ${warnRed ? 'text-red-500' : warnYellow ? 'text-amber-600' : 'text-brand-600'}`}>
                  {riskPct.toFixed(1)}%
                </span>
              </label>
              <input
                type="number"
                min="0.1"
                max="10"
                step="0.1"
                value={riskPct}
                onChange={e => handleRiskChange(e.target.value)}
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 mb-1.5"
              />
              <input
                type="range"
                min="0.1"
                max="5"
                step="0.1"
                value={Math.min(riskPct, 5)}
                onChange={e => handleRiskChange(e.target.value)}
                className="w-full h-1.5 appearance-none rounded-full cursor-pointer"
                style={{
                  background: `linear-gradient(to right, ${warnRed ? '#ef4444' : warnYellow ? '#f59e0b' : '#1a56db'} ${Math.min(riskPct / 5 * 100, 100)}%, #e5e7eb ${Math.min(riskPct / 5 * 100, 100)}%)`,
                }}
              />
              <div className="flex justify-between text-xs text-gray-400 mt-0.5">
                <span>0.1%</span>
                <span className="text-amber-500">2%</span>
                <span className="text-red-400">5%</span>
              </div>
            </div>
          </div>

          {/* Calculated Metrics */}
          {entry > 0 && stop > 0 ? (
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
              <MetricBox
                label="Dollar at Risk"
                value={`$${dollarRisk.toFixed(2)}`}
                sub={`${riskPct}% of account`}
                color="text-red-600"
                bg="bg-red-50"
              />
              <MetricBox
                label="Shares to Buy"
                value={shares ?? '—'}
                sub={riskPerShare ? `$${riskPerShare.toFixed(2)}/share risk` : ''}
                color="text-brand-700"
                bg="bg-brand-50"
              />
              <MetricBox
                label="Position Value"
                value={positionValue ? `$${positionValue.toFixed(0).replace(/\B(?=(\d{3})+(?!\d))/g, ',')}` : '—'}
                sub={pctDeployed ? `${pctDeployed.toFixed(1)}% of account` : ''}
              />
              <MetricBox
                label="Stop Distance"
                value={stopDistPct ? `${stopDistPct.toFixed(2)}%` : '—'}
                sub={riskPerShare ? `$${riskPerShare.toFixed(2)} per share` : ''}
                color="text-red-500"
              />
              {tgt > 0 && (
                <>
                  <MetricBox
                    label="Target Gain"
                    value={targetGainPct ? `+${targetGainPct.toFixed(2)}%` : '—'}
                    sub={targetGainDollar ? `+$${targetGainDollar.toFixed(0)}` : ''}
                    color="text-emerald-600"
                    bg="bg-emerald-50"
                  />
                  <MetricBox
                    label="Risk / Reward"
                    value={rr ? `${rr.toFixed(2)}:1` : '—'}
                    sub={rr && rr >= 2 ? '✓ Meets 2:1 min' : rr ? '✗ Below 2:1 min' : ''}
                    color={rr && rr >= 2 ? 'text-emerald-600' : 'text-amber-600'}
                  />
                </>
              )}
            </div>
          ) : (
            <div className="text-xs text-gray-400 text-center py-4 bg-gray-50 rounded-lg">
              Load a stock analysis to see real-time position sizing calculations.
            </div>
          )}
        </div>
      )}
    </div>
  )
}
