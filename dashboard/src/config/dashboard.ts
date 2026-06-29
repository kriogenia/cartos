import type { WidgetConfig } from '../types/dashboard'
import { PortfolioCard } from '../widgets/PortfolioCard'
import { ReportTable } from '../widgets/ReportTable'
import { ProfitChart } from '../widgets/ProfitChart'

export const PORTFOLIO_NAME = (import.meta.env.VITE_PORTFOLIO_NAME as string) ?? 'moderado'

export const GRID_COLS = 12

export const widgets: WidgetConfig[] = [
  {
    id: 'portfolio-card',
    title: 'Portfolio Overview',
    component: PortfolioCard,
    grid: { col: 1, row: 1, colSpan: 3 },
  },
  {
    id: 'profit-chart',
    title: 'Profit Over Time',
    component: ProfitChart,
    grid: { col: 4, row: 1, colSpan: 9, rowSpan: 1 },
  },
  {
    id: 'report-table',
    title: 'Report',
    component: ReportTable,
    grid: { col: 1, row: 2, colSpan: 12 },
  },
]
