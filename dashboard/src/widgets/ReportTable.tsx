import { useReport } from '../hooks/useReport'
import { LoadingSpinner } from '../components/LoadingSpinner'
import { ErrorBanner } from '../components/ErrorBanner'
import type { DataRow, MeanRow } from '../types/api'

interface Props {
  portfolioName: string
}

function formatDate(row: DataRow): string {
  if (row.month === null) return String(row.year)
  if (row.day === null) return `${row.year}-${String(row.month).padStart(2, '0')}`
  return `${row.year}-${String(row.month).padStart(2, '0')}-${String(row.day).padStart(2, '0')}`
}

function fmt(value: string | null, decimals = 2): string {
  if (value === null) return '—'
  const n = parseFloat(value)
  return n.toLocaleString('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals })
}

function fmtPct(value: string | null): string {
  if (value === null) return '—'
  return `${fmt(value)}%`
}

function profitClass(value: string | null): string {
  if (!value) return ''
  return parseFloat(value) >= 0 ? 'text-green' : 'text-red'
}

const TH = ({ children }: { children: React.ReactNode }) => (
  <th className="px-3 py-2 text-left text-xs font-semibold uppercase tracking-wider text-subtext0 whitespace-nowrap">
    {children}
  </th>
)

function DataCells({ row, currency }: { row: DataRow | MeanRow; currency: string }) {
  return (
    <>
      <td className="px-3 py-2 font-mono text-xs text-text">{`${currency}${fmt(row.contribution)}`}</td>
      <td className="px-3 py-2 font-mono text-xs text-text">{`${currency}${fmt(row.charge)}`}</td>
      <td className="px-3 py-2 font-mono text-xs text-text">{`${currency}${fmt(row.value)}`}</td>
      <td className="px-3 py-2 font-mono text-xs text-text">{`${currency}${fmt(row.investment)}`}</td>
      <td className={`px-3 py-2 font-mono text-xs ${profitClass(row.profit.amount)}`}>{`${currency}${fmt(row.profit.amount)}`}</td>
      <td className={`px-3 py-2 font-mono text-xs ${profitClass(row.profit.pct)}`}>{fmtPct(row.profit.pct)}</td>
      <td className={`px-3 py-2 font-mono text-xs ${profitClass(row.profit.variance)}`}>{row.profit.variance !== null ? `${currency}${fmt(row.profit.variance)}` : '—'}</td>
      <td className={`px-3 py-2 font-mono text-xs ${profitClass(row.profit.variance_pct)}`}>{fmtPct(row.profit.variance_pct)}</td>
      <td className={`px-3 py-2 font-mono text-xs ${profitClass(row.profit.ytd)}`}>{`${currency}${fmt(row.profit.ytd)}`}</td>
      <td className={`px-3 py-2 font-mono text-xs ${profitClass(row.profit.ytd_pct)}`}>{fmtPct(row.profit.ytd_pct)}</td>
    </>
  )
}

export function ReportTable({ portfolioName }: Props) {
  const { data, loading, error } = useReport(portfolioName, 'month')

  if (loading) return <LoadingSpinner />
  if (error) return <ErrorBanner message={error} />
  if (!data) return null

  const currency = data.currency === 'EUR' ? '€' : data.currency

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm border-collapse">
        <thead>
          <tr className="border-b border-surface1">
            <TH>Date</TH>
            <TH>Contribution</TH>
            <TH>Charge</TH>
            <TH>Value</TH>
            <TH>Investment</TH>
            <TH>Profit</TH>
            <TH>Profit %</TH>
            <TH>Variance</TH>
            <TH>Variance %</TH>
            <TH>YTD</TH>
            <TH>YTD %</TH>
          </tr>
        </thead>
        <tbody>
          {data.data.map((row, i) => (
            <tr
              key={i}
              className={`border-b border-surface1/50 hover:bg-surface1/30 transition-colors ${i % 2 === 1 ? 'bg-mantle/30' : ''}`}
            >
              <td className="px-3 py-2 font-mono text-xs text-subtext1 whitespace-nowrap">{formatDate(row)}</td>
              <DataCells row={row} currency={currency} />
            </tr>
          ))}
          <tr className="border-t-2 border-surface2 bg-surface1/40">
            <td className="px-3 py-2 font-mono text-xs text-lavender font-semibold">Mean</td>
            <DataCells row={data.aggregations.mean} currency={currency} />
          </tr>
        </tbody>
      </table>
    </div>
  )
}
