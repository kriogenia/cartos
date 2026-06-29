import type { WidgetConfig } from '../types/dashboard'
import { PORTFOLIO_NAME } from '../config/dashboard'

interface Props {
  config: WidgetConfig
}

export function Widget({ config }: Props) {
  const { title, component: Component, grid } = config

  const style: React.CSSProperties = {
    gridColumn: `${grid.col} / span ${grid.colSpan}`,
    gridRow: grid.rowSpan ? `${grid.row} / span ${grid.rowSpan}` : String(grid.row),
  }

  return (
    <div style={style} className="bg-surface0 rounded-xl p-4 flex flex-col gap-3 min-h-0">
      <h2 className="text-xs font-semibold uppercase tracking-widest text-subtext0 shrink-0">
        {title}
      </h2>
      <div className="flex-1 min-h-0">
        <Component portfolioName={PORTFOLIO_NAME} />
      </div>
    </div>
  )
}
