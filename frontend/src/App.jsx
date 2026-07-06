import { Routes, Route } from 'react-router-dom'
import { useEffect, useState } from 'react'
import Navbar from './components/Navbar'
import Dashboard from './pages/Dashboard'
import Scanner from './pages/Scanner'
import Analysis from './pages/Analysis'
import Watchlist from './pages/Watchlist'
import Journal from './pages/Journal'
import api from './utils/api'

export default function App() {
  const [demoMode, setDemoMode] = useState(false)
  const [bannerDismissed, setBannerDismissed] = useState(false)

  useEffect(() => {
    api.get('/health')
      .then(res => setDemoMode(res.data.demo_mode))
      .catch(() => setDemoMode(true))
  }, [])

  return (
    <div className="min-h-screen bg-gray-50">
      <Navbar />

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
        </Routes>
      </main>
    </div>
  )
}
