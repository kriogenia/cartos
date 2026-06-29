import { usePortfolio } from '../hooks/usePortfolio'
import { LoadingSpinner } from '../components/LoadingSpinner'
import { ErrorBanner } from '../components/ErrorBanner'

interface Props {
  portfolioName: string
}

function StatRow({ label, value, valueClass }: { label: string; value: string; valueClass?: string }) {
  return (
    <div className="flex justify-between items-baseline py-2 border-b border-surface1 last:border-0">
      <span className="text-subtext0 text-sm">{label}</span>
      <span className={`font-mono text-sm font-medium ${valueClass ?? 'text-text'}`}>{value}</span>
    </div>
  )
}

function profitColor(value: string | null): string {
  if (!value) return 'text-text'
  return parseFloat(value) >= 0 ? 'text-green' : 'text-red'
}

export function PortfolioCard({ portfolioName }: Props) {
  const { data, loading, error } = usePortfolio(portfolioName)

  if (loading) return <LoadingSpinner />
  if (error) return <ErrorBanner message={error} />
  if (!data) return null

  const currency = data.currency === 'EUR' ? '€' : data.currency

  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-center justify-between mb-2">
        <span className="text-lavender font-semibold text-lg">{data.name}</span>
        <span className="text-xs text-overlay0 bg-surface1 px-2 py-0.5 rounded-full">{data.currency}</span>
      </div>
      <StatRow label="Current value" value={`${currency}${parseFloat(data.amount).toLocaleString('en-US', { minimumFractionDigits: 2 })}`} />
      <StatRow label="Invested" value={`${currency}${parseFloat(data.investment).toLocaleString('en-US', { minimumFractionDigits: 2 })}`} />
      <StatRow
        label="Profit"
        value={`${currency}${parseFloat(data.profit).toLocaleString('en-US', { minimumFractionDigits: 2 })}`}
        valueClass={profitColor(data.profit)}
      />
      <StatRow
        label="Profit %"
        value={data.profit_percent ? `${data.profit_percent}%` : '—'}
        valueClass={profitColor(data.profit_percent)}
      />
      <StatRow label="Since" value={data.creation_date} />
    </div>
  )
}
