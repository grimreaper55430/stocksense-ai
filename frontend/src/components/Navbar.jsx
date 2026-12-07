import { NavLink } from 'react-router-dom'
import { BarChart2, Search, Star, BookOpen, LayoutDashboard, FileSearch, Target } from 'lucide-react'

const links = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/scanner', label: 'Scanner', icon: Search },
  { to: '/stock', label: 'Search', icon: FileSearch },
  { to: '/watchlist', label: 'Watchlist', icon: Star },
  { to: '/journal', label: 'Journal', icon: BookOpen },
  { to: '/accuracy', label: 'Accuracy', icon: Target },
]

export default function Navbar() {
  return (
    <nav className="bg-white border-b border-gray-200 sticky top-0 z-40">
      <div className="max-w-screen-xl mx-auto px-4 sm:px-6 flex items-center h-14 gap-8">
        <NavLink to="/" className="flex items-center gap-2 text-brand-600 font-bold text-lg shrink-0">
          <BarChart2 size={22} />
          <span>StockSense AI</span>
        </NavLink>

        <div className="flex items-center gap-1">
          {links.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-1.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors duration-150 ${
                  isActive
                    ? 'bg-brand-50 text-brand-600'
                    : 'text-gray-600 hover:bg-gray-100 hover:text-gray-900'
                }`
              }
            >
              <Icon size={15} />
              {label}
            </NavLink>
          ))}
        </div>

        <div className="ml-auto text-xs text-gray-400 font-medium">
          Paper Trading Practice
        </div>
      </div>
    </nav>
  )
}
