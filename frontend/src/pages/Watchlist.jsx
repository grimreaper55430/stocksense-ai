import { useEffect, useState } from 'react'
import { Star, SortAsc } from 'lucide-react'
import StockCard from '../components/StockCard'
import api from '../utils/api'

const SORT_OPTIONS = [
  { value: 'date_added', label: 'Date Added' },
  { value: 'ai_score', label: 'AI Score' },
  { value: 'ticker', label: 'Alphabetical' },
]

export default function Watchlist() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [sortBy, setSortBy] = useState('date_added')
  const [checkingTicker, setCheckingTicker] = useState(null)
  const [message, setMessage] = useState('')

  const fetchWatchlist = () => {
    setLoading(true)
    api.get('/watchlist')
      .then(res => setItems(res.data))
      .catch(console.error)
      .finally(() => setLoading(false))
  }

  useEffect(() => { fetchWatchlist() }, [])

  const handleRemove = async (ticker) => {
    try {
      await api.delete(`/watchlist/${ticker}`)
      setItems(prev => prev.filter(i => i.ticker !== ticker))
      setMessage(`${ticker} removed from watchlist.`)
      setTimeout(() => setMessage(''), 3000)
    } catch (err) {
      setMessage(err.message)
    }
  }

  const handleCheck = async (ticker) => {
    setCheckingTicker(ticker)
    try {
      const res = await api.post(`/watchlist/${ticker}/check`)
      setItems(prev => prev.map(i =>
        i.ticker === ticker
          ? { ...i, ai_score: res.data.score, price: res.data.price, change_pct: res.data.change_pct, rsi: res.data.rsi }
          : i
      ))
      setMessage(`${ticker} refreshed — Score: ${res.data.score}`)
      setTimeout(() => setMessage(''), 4000)
    } catch (err) {
      setMessage(err.message)
    } finally {
      setCheckingTicker(null)
    }
  }

  const sorted = [...items].sort((a, b) => {
    if (sortBy === 'ai_score') return b.ai_score - a.ai_score
    if (sortBy === 'ticker') return a.ticker.localeCompare(b.ticker)
    return new Date(b.date_added) - new Date(a.date_added)
  })

  return (
    <div className="space-y-5 animate-fade-in">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div className="flex items-center gap-2">
          <Star size={20} className="text-brand-600" />
          <h1 className="text-xl font-bold text-gray-900">Watchlist</h1>
          <span className="text-sm text-gray-400">({items.length})</span>
        </div>

        <div className="flex items-center gap-2">
          {message && (
            <span className="text-xs text-brand-600 bg-brand-50 px-3 py-1.5 rounded-full animate-fade-in">
              {message}
            </span>
          )}
          <div className="flex items-center gap-2">
            <SortAsc size={14} className="text-gray-400" />
            <select
              value={sortBy}
              onChange={e => setSortBy(e.target.value)}
              className="text-sm border border-gray-300 rounded-lg px-2 py-1.5 focus:outline-none focus:ring-2 focus:ring-brand-500"
            >
              {SORT_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
            </select>
          </div>
        </div>
      </div>

      {loading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
          {[...Array(6)].map((_, i) => (
            <div key={i} className="skeleton rounded-xl h-36" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <div className="card p-16 text-center">
          <Star size={36} className="mx-auto mb-3 text-gray-300" />
          <h3 className="font-semibold text-gray-700 mb-1">Your watchlist is empty</h3>
          <p className="text-sm text-gray-400">
            Add stocks from the Scanner or Analysis page using the <strong>Watchlist</strong> button.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
          {sorted.map(stock => (
            <StockCard
              key={stock.ticker}
              stock={stock}
              onRemove={handleRemove}
              onCheck={checkingTicker === stock.ticker ? null : handleCheck}
            />
          ))}
        </div>
      )}
    </div>
  )
}
