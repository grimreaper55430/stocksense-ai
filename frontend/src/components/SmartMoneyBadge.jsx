import { Info } from 'lucide-react'

export default function SmartMoneyBadge({ smartMoney }) {
  if (!smartMoney) return null

  const { insider_buys_30d, insider_sells_30d, last_buy } = smartMoney

  if (insider_buys_30d >= 1) {
    const tooltip = last_buy
      ? `${last_buy.name} bought ${last_buy.shares.toLocaleString()} shares on ${last_buy.date} (SEC Form 4)`
      : 'Insider bought shares in the last 30 days (SEC Form 4)'
    return (
      <span className="inline-flex items-center gap-1">
        <span
          title={tooltip}
          className="text-xs font-semibold px-2 py-0.5 rounded-full border bg-emerald-50 text-emerald-700 border-emerald-200 whitespace-nowrap cursor-default"
        >
          💰 Insider buying
        </span>
        <Info
          size={12}
          className="text-gray-300 hover:text-gray-500 cursor-default"
          title="SEC Form 4 reports trades by company executives and directors, filed within 2 business days."
        />
      </span>
    )
  }

  if (insider_sells_30d >= 3 && insider_buys_30d === 0) {
    return (
      <span className="inline-flex items-center gap-1">
        <span
          title={`${insider_sells_30d} insider sales in the last 30 days (SEC Form 4)`}
          className="text-xs font-semibold px-2 py-0.5 rounded-full border bg-gray-100 text-gray-500 border-gray-200 whitespace-nowrap cursor-default"
        >
          Insider selling
        </span>
        <Info
          size={12}
          className="text-gray-300 hover:text-gray-500 cursor-default"
          title="SEC Form 4 reports trades by company executives and directors, filed within 2 business days."
        />
      </span>
    )
  }

  return null
}
