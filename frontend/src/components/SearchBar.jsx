import { useState } from 'react'
import { Search as SearchIcon, Loader2 } from 'lucide-react'

export default function SearchBar({ onSearch, loading }) {
  const [value, setValue] = useState('')

  const submit = (e) => {
    e.preventDefault()
    const symbol = value.trim().toUpperCase()
    if (!symbol) return
    onSearch(symbol)
  }

  return (
    <form onSubmit={submit} className="flex items-center gap-2">
      <div className="relative flex-1 max-w-sm">
        <SearchIcon size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
        <input
          type="text"
          value={value}
          onChange={e => setValue(e.target.value.toUpperCase())}
          placeholder="Search ticker (e.g. AAPL)"
          disabled={loading}
          className="w-full pl-9 pr-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 disabled:bg-gray-50 disabled:text-gray-400"
        />
      </div>
      <button
        type="submit"
        disabled={loading || !value.trim()}
        className="btn-primary flex items-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed"
      >
        {loading ? <Loader2 size={14} className="animate-spin" /> : <SearchIcon size={14} />}
        Search
      </button>
    </form>
  )
}
