import { useNavigate } from 'react-router-dom'
import { TrendingUp, TrendingDown, Minus, Star, X, RefreshCw } from 'lucide-react'

function ScoreBadge({ score }) {
  const color =
    score >= 7.5 ? 'bg-emerald-100 text-emerald-700 border-emerald-200' :
    score >= 5.5 ? 'bg-amber-100 text-amber-700 border-amber-200' :
                   'bg-red-100 text-red-600 border-red-200'
  return (
    <span className={`inline-flex items-center justify-center w-8 h-8 rounded-full border font-bold text-sm ${color}`}>
      {score}
    </span>
  )
}

export default function StockCard({ stock, onRemove, onCheck }) {
  const navigate = useNavigate()
  const isUp = stock.change_pct >= 0

  return (
    <div className="card p-4 animate-slide-up hover:shadow-md transition-shadow duration-200">
      <div className="flex items-start justify-between mb-3">
        <div className="flex items-center gap-3">
          <ScoreBadge score={stock.ai_score ?? stock.score ?? 0} />
          <div>
            <button
              onClick={() => navigate(`/analysis/${stock.ticker}`)}
              className="font-bold text-gray-900 hover:text-brand-600 transition-colors"
            >
              {stock.ticker}
            </button>
            <p className="text-xs text-gray-500 truncate max-w-[140px]">{stock.company}</p>
          </div>
        </div>

        <div className="flex items-center gap-1">
          {onCheck && (
            <button
              onClick={() => onCheck(stock.ticker)}
              className="p-1.5 text-gray-400 hover:text-brand-600 hover:bg-brand-50 rounded-lg transition-colors"
              title="Re-run analysis"
            >
              <RefreshCw size={14} />
            </button>
          )}
          {onRemove && (
            <button
              onClick={() => onRemove(stock.ticker)}
              className="p-1.5 text-gray-400 hover:text-red-500 hover:bg-red-50 rounded-lg transition-colors"
              title="Remove from watchlist"
            >
              <X size={14} />
            </button>
          )}
        </div>
      </div>

      <div className="flex items-end justify-between">
        <div>
          <div className="text-xl font-bold text-gray-900">
            ${stock.price?.toFixed(2)}
          </div>
          <div className={`flex items-center gap-1 text-sm font-medium ${isUp ? 'text-up' : 'text-down'}`}>
            {isUp ? <TrendingUp size={13} /> : <TrendingDown size={13} />}
            {isUp ? '+' : ''}{stock.change_pct?.toFixed(2)}%
          </div>
        </div>

        <div className="text-right">
          <div className="text-xs text-gray-500 mb-1">RSI</div>
          <div className={`text-sm font-semibold ${
            stock.rsi < 35 ? 'text-emerald-600' : stock.rsi > 70 ? 'text-red-500' : 'text-gray-700'
          }`}>
            {stock.rsi?.toFixed(1)}
          </div>
        </div>
      </div>

      {stock.notes && (
        <div className="mt-3 pt-3 border-t border-gray-100">
          <p className="text-xs text-gray-500 italic line-clamp-2">{stock.notes}</p>
        </div>
      )}

      {stock.date_added && (
        <div className="mt-2 text-xs text-gray-400">
          Added {new Date(stock.date_added).toLocaleDateString()}
        </div>
      )}
    </div>
  )
}
