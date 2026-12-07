import { Routes, Route } from 'react-router-dom'
import { useEffect, useState } from 'react'
import Navbar from './components/Navbar'
import Dashboard from './pages/Dashboard'
import Scanner from './pages/Scanner'
import Analysis from './pages/Analysis'
import Watchlist from './pages/Watchlist'
import Journal from './pages/Journal'
import Stock from './pages/Stock'
import ScoreTracker from './pages/ScoreTracker'
import api from './utils/api'

export default function App() {
  const [demoMode, setDemoMode] = useState(false)
  const [bannerDismissed, setBannerDismissed] = useState(false)
  const [candleStatus, setCandleStatus] = useState(null)

  useEffect(() => {
    api.get('/health')
      .then(res => setDemoMode(res.data.demo_mode))
      .catch(() => setDemoMode(true))
  }, [])

  useEffect(() => {
    let cancelled = false
    const poll = () => {
      api.get('/candles/status')
        .then(res => { if (!cancelled) setCandleStatus(res.data) })
        .catch(() => {})
    }
    poll()
    const interval = setInterval(poll, 5000)
    return () => { cancelled = true; clearInterval(interval) }
  }, [])

  return (
    <div className="min-h-screen bg-gray-50">
      <Navbar />

      {candleStatus?.warming && (
        <div className="bg-gray-50 border-b border-gray-200 text-gray-400 text-xs px-4 py-1.5 text-center">
          Warming market data… {candleStatus.done}/{candleStatus.total}
        </div>
      )}

      {demoMode && !bannerDismissed && (
        <div className="bg-brand-600 text-white px-4 py-2.5 flex items-center justify-between text-sm animate-fade-in">
          <div className="flex items-center gap-2">
            <span className="text-blue-200">ℹ</span>
            <span>
              Running in <strong>demo mode</strong> — add your Gemini API key to{' '}
              <code className="bg-blue-700 px-1.5 py-0.5 rounded text-xs">backend/.env</code>{' '}
              to enable real AI analysis.
            </span>
          </div>
          <button
            onClick={() => setBannerDismissed(true)}
            className="text-blue-200 hover:text-white ml-4 font-bold"
          >
            ×
          </button>
        </div>
      )}

      <main className="max-w-screen-xl mx-auto px-4 sm:px-6 py-6">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/scanner" element={<Scanner />} />
          <Route path="/analysis/:ticker" element={<Analysis />} />
          <Route path="/watchlist" element={<Watchlist />} />
          <Route path="/journal" element={<Journal />} />
          <Route path="/accuracy" element={<ScoreTracker />} />
          <Route path="/stock" element={<Stock />} />
          <Route path="/stock/:symbol" element={<Stock />} />
        </Routes>
      </main>
    </div>
  )
}
