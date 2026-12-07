import { useState, useEffect, useCallback } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import SearchBar from '../components/SearchBar'
import StockDetail from '../components/StockDetail'
import api from '../utils/api'

export default function Stock() {
  const { symbol } = useParams()
  const navigate = useNavigate()
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(false)

  const fetchStock = useCallback((sym) => {
    setLoading(true)
    setError(false)
    api.get(`/stock/${sym}`)
      .then(res => setData(res.data))
      .catch(() => {
        setError(true)
        setData(null)
      })
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    if (symbol) fetchStock(symbol.toUpperCase())
  }, [symbol, fetchStock])

  const handleSearch = (sym) => {
    if (sym === symbol?.toUpperCase()) {
      fetchStock(sym)
    } else {
      navigate(`/stock/${sym}`)
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <h1 className="text-xl font-bold text-gray-900">Search</h1>
        <SearchBar onSearch={handleSearch} loading={loading} />
      </div>
      <StockDetail data={data} loading={loading} error={error} symbol={symbol?.toUpperCase()} />
    </div>
  )
}
