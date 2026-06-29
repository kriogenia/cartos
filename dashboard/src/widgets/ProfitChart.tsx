import { useState } from 'react'
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from 'recharts'
import { useReport } from '../hooks/useReport'
import { LoadingSpinner } from '../components/LoadingSpinner'
import { ErrorBanner } from '../components/ErrorBanner'
import type { Period, DataRow } from '../types/api'

interface Props {
  portfolioName: string
}

function formatDate(row: DataRow, period: Period): string {
  if (period === 'year') return String(row.year)
  return `${row.year}-${String(row.month ?? 1).padStart(2, '0')}`
}

export function ProfitChart({ portfolioName }: Props) {
  const [period, setPeriod] = useState<Period>('month')
  const { data, loading, error } = useReport(portfolioName, period)

  const chartData = data?.data.map(row => ({
    date: formatDate(row, period),
    profit: parseFloat(row.profit.amount),
    value: parseFloat(row.value),
  })) ?? []

  const currency = data?.currency === 'EUR' ? '€' : (data?.currency ?? '')

  return (
    <div className="flex flex-col gap-3 h-full">
      <div className="flex gap-1 shrink-0">
        {(['month', 'year'] as Period[]).map(p => (
          <button
            key={p}
            onClick={() => setPeriod(p)}
            className={`px-3 py-1 rounded-md text-xs font-medium capitalize transition-colors cursor-pointer ${
              period === p
                ? 'bg-mauve text-crust'
                : 'bg-surface1 text-subtext0 hover:bg-surface2 hover:text-text'
            }`}
          >
            {p === 'month' ? 'Monthly' : 'Yearly'}
          </button>
        ))}
      </div>

      {loading && <LoadingSpinner />}
      {error && <ErrorBanner message={error} />}

      {!loading && !error && (
        <div className="flex-1 min-h-48">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData} margin={{ top: 4, right: 8, bottom: 0, left: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#363a4f" />
              <XAxis
                dataKey="date"
                tick={{ fill: '#a5adcb', fontSize: 11 }}
                axisLine={{ stroke: '#494d64' }}
                tickLine={false}
              />
              <YAxis
                tick={{ fill: '#a5adcb', fontSize: 11 }}
                axisLine={false}
                tickLine={false}
                tickFormatter={v => `${currency}${Number(v).toLocaleString('en-US', { maximumFractionDigits: 0 })}`}
                width={70}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#1e2030',
                  border: '1px solid #363a4f',
                  borderRadius: '8px',
                  color: '#cad3f5',
                  fontSize: 12,
                }}
                formatter={(value) => {
                  const n = typeof value === 'number' ? value : parseFloat(String(value))
                  return [`${currency}${n.toLocaleString('en-US', { minimumFractionDigits: 2 })}`, 'Profit']
                }}
              />
              <Line
                type="monotone"
                dataKey="profit"
                stroke="#c6a0f6"
                strokeWidth={2}
                dot={false}
                activeDot={{ r: 4, fill: '#c6a0f6' }}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  )
}
