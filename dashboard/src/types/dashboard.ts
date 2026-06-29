export interface GridPosition {
  col: number
  row: number
  colSpan: number
  rowSpan?: number
}

export interface WidgetConfig {
  id: string
  title: string
  component: React.ComponentType<{ portfolioName: string }>
  grid: GridPosition
}
