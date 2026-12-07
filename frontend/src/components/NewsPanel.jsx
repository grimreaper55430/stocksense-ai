import { useEffect, useState } from 'react'
import { Newspaper } from 'lucide-react'
import api from '../utils/api'

function relativeTime(iso) {
  if (!iso) return ''
  const diffMin = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000))
  if (diffMin < 60) return `${diffMin}m ago`
  const diffHr = Math.round(diffMin / 60)
  if (diffHr < 24) return `${diffHr}h ago`
  return `${Math.round(diffHr / 24)}d ago`
}

function SentimentDot({ sentiment }) {
  const color =
    sentiment === 'bullish' ? 'bg-emerald-500' :
    sentiment === 'bearish' ? 'bg-red-500' :
    'bg-gray-300'
  return <span title={sentiment} className={`mt-1 inline-block w-2 h-2 rounded-full shrink-0 ${color}`} />
}

function PanelShell({ children }) {
  return (
    <div className="card p-5 space-y-4">
      <div className="flex items-center gap-2">
        <Newspaper size={16} className="text-brand-600" />
        <span className="font-semibold text-gray-700 text-sm">Open Trade News</span>
      </div>
      {children}
    </div>
  )
}

export default function NewsPanel() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    api.get('/news/open-trades')
      .then(res => { if (!cancelled) setData(res.data) })
      .catch(err => { if (!cancelled) setError(err.message) })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [])

  if (loading) {
    return (
      <PanelShell>
        <div className="space-y-2 animate-pulse">
          {[...Array(3)].map((_, i) => <div key={i} className="h-10 skeleton rounded-lg" />)}
        </div>
      </PanelShell>
    )
  }

  if (error) {
    return (
      <PanelShell>
        <p className="text-sm text-red-500 text-center py-4">Couldn't load news: {error}</p>
      </PanelShell>
    )
  }

  if (data?.polygon_key_present === false) {
    return (
      <PanelShell>
        <p className="text-sm text-gray-400 text-center py-4">
          Add POLYGON_API_KEY to backend/.env to enable news
        </p>
      </PanelShell>
    )
  }

  const tickers = data?.tickers || {}
  const tickerList = Object.keys(tickers)

  if (tickerList.length === 0) {
    return (
      <PanelShell>
        <p className="text-sm text-gray-400 text-center py-4">
          No open positions — news alerts appear here when you enter a trade
        </p>
      </PanelShell>
    )
  }

  return (
    <PanelShell>
      {tickerList.map(ticker => {
        const t = tickers[ticker]
        return (
          <div key={ticker} className="space-y-2">
            <div className="flex items-center gap-1.5">
              <span className="font-bold text-gray-900 text-sm">{ticker}</span>
              {t.has_bearish_recent && (
                <span title="Recent bearish news" className="text-sm">⚠️</span>
              )}
            </div>
            {t.articles.length === 0 ? (
              <p className="text-xs text-gray-400">No recent news.</p>
            ) : (
              <ul className="space-y-2">
                {t.articles.map(a => (
                  <li key={a.id} className="flex items-start gap-2 text-xs">
                    <SentimentDot sentiment={a.sentiment} />
                    <div className="min-w-0">
                      <a
                        href={a.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-gray-800 hover:text-brand-600 font-medium leading-snug"
                      >
                        {a.headline}
                      </a>
                      <div className="text-gray-400 mt-0.5">
                        {a.source}{a.source && a.published_utc ? ' · ' : ''}{relativeTime(a.published_utc)}
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )
      })}
    </PanelShell>
  )
}
