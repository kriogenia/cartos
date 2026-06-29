# Context

Cartos is a portfolio tracking app with a Python FastAPI backend (`service/`) and a Rust CLI. The `dashboard/` directory is empty and ready to build. The goal is a locally-served static dashboard styled like Datadog's widget grid: a fixed layout defined in a single config file, dark Catppuccin Macchiato theme, easy to extend with new widgets.

---

# Tech Stack

| Concern | Choice | Reason |
|---|---|---|
| Framework | React + Vite | Component model = clean widget abstraction; Vite = fast dev + static build |
| Language | TypeScript | As requested |
| Styling | Tailwind CSS v3 | Catppuccin tokens as color extensions; stable ecosystem |
| Charts | Recharts | React-native, TypeScript-first, no extra deps |
| Data fetching | Plain `fetch` hooks | No React Query needed for a dashboard this size |

---

# Folder Structure

```
dashboard/
├── index.html
├── package.json
├── tsconfig.json
├── vite.config.ts
├── tailwind.config.ts
├── postcss.config.js
└── src/
    ├── main.tsx                  # ReactDOM.createRoot
    ├── App.tsx                   # Grid shell — maps config → Widget
    ├── index.css                 # @tailwind directives + body base styles
    ├── config/
    │   └── dashboard.ts          # ONLY file to edit for layout changes
    ├── types/
    │   ├── api.ts                # Portfolio, Report, DataRow, Profit types
    │   └── dashboard.ts          # WidgetConfig, GridPosition interfaces
    ├── hooks/
    │   ├── usePortfolio.ts       # fetch /v1/portfolio/:name
    │   └── useReport.ts          # fetch /v1/portfolio/:name/report?period=
    ├── components/
    │   ├── Widget.tsx            # Generic wrapper: applies CSS grid + title bar
    │   ├── LoadingSpinner.tsx
    │   └── ErrorBanner.tsx
    └── widgets/
        ├── PortfolioCard.tsx
        ├── ReportTable.tsx
        └── ProfitChart.tsx
```

---

# Key Design Decisions

## Portfolio Name — current & future

The active portfolio is set via a `VITE_PORTFOLIO_NAME` env variable (read by Vite at build/dev time). A `.env` file in `dashboard/` defaults it to `moderado`. Every widget receives `portfolioName: string` as a prop (never hardcoded inside a widget), so adding a portfolio selector later is just a matter of lifting that state into `App.tsx`.

```
# dashboard/.env
VITE_PORTFOLIO_NAME=moderado
```

```typescript
// src/config/dashboard.ts
export const PORTFOLIO_NAME = import.meta.env.VITE_PORTFOLIO_NAME ?? 'moderado'
```

## Grid Layout Contract

Widget positions live entirely in `config/dashboard.ts`. Changing `col`/`row`/`colSpan` is all that's needed to rearrange the layout. Adding a new widget = one import + one object in the array.

```typescript
// src/config/dashboard.ts
export const GRID_COLS = 12

export const widgets: WidgetConfig[] = [
  { id: 'portfolio-card', title: 'Portfolio Overview', component: PortfolioCard,
    grid: { col: 1, row: 1, colSpan: 4 } },
  { id: 'profit-chart',   title: 'Profit Over Time',   component: ProfitChart,
    grid: { col: 5, row: 1, colSpan: 8 } },
  { id: 'report-table',   title: 'Report',             component: ReportTable,
    grid: { col: 1, row: 2, colSpan: 12 } },
]
```

## Widget Wrapper

`Widget.tsx` reads the `GridPosition` and applies it via inline `style` (not dynamic Tailwind classes — Tailwind JIT can't generate arbitrary `col-start-*` values at runtime). Every widget receives a single `portfolioName: string` prop.

```typescript
// src/types/dashboard.ts
interface GridPosition { col: number; row: number; colSpan: number; rowSpan?: number }
interface WidgetConfig {
  id: string
  title: string
  component: React.ComponentType<{ portfolioName: string }>
  grid: GridPosition
}
```

## Catppuccin Macchiato via Tailwind

Palette defined as Tailwind color extensions in `tailwind.config.ts` → classes like `bg-base`, `bg-surface0`, `text-text`, `text-green`, `text-red`, `text-mauve` available everywhere.

## Vite Proxy (no CORS changes needed)

`/api/...` in the browser is proxied to `http://localhost:8000` with the `/api` prefix stripped. FastAPI routes remain unchanged.

---

# Widget Implementations

### PortfolioCard
- Fetches via `usePortfolio(name)`
- Displays: name, currency, current value, total invested, profit (colored green/red), profit %, creation date
- Simple grid of stat pairs

### ReportTable
- Fetches via `useReport(name, 'month')` (default; period fixed for table)
- Renders `report.data` rows — date formatted as `YYYY-MM` (year only when `month` is null)
- Appends `aggregations.mean` as a distinct "Mean" row (bold, slightly different background)
- Profit/variance values colored: positive → `text-green`, negative → `text-red`
- Columns: Date | Contribution | Charge | Value | Investment | Profit | Profit% | Variance | Variance% | YTD | YTD%
- `overflow-x: auto` container for narrow screens

### ProfitChart
- Local `period: 'month' | 'year'` state with two toggle buttons
- Fetches via `useReport(name, period)` — refetches on toggle
- Recharts `<ResponsiveContainer><LineChart>` with `profit.amount` on Y, date string on X
- Line color: Macchiato `mauve` (`#c6a0f6`)
- Note: API `limit` max is 49 (`lt=50`) — use `?limit=49`

---

# Justfiles

### `dashboard/justfile`
```just
# Install dependencies
install:
  npm install

# Start the Vite dev server
run:
  npm run dev

# Build static files
build:
  npm run build
```

### Root `justfile` (create at repo root)
```just
# Launch the service and dashboard together
run:
  #!/usr/bin/env bash
  (cd service && uv run fastapi dev) &
  (cd dashboard && npm run dev)
```

---

# Plan Document

Save this plan as `dashboard/PLAN.md` in the repo for future reference.

---

# Implementation Steps

1. **Scaffold**: `npm create vite@latest . -- --template react-ts` inside `dashboard/`, install deps
   ```
   npm install recharts
   npm install -D tailwindcss postcss autoprefixer
   npx tailwindcss init -p --ts
   ```
2. **Justfiles**: create `dashboard/justfile` and root `justfile`
3. **Env + Config**: create `dashboard/.env` with `VITE_PORTFOLIO_NAME=moderado`; wire up `vite.config.ts` (proxy), `tailwind.config.ts` (Macchiato palette), `index.css` (body styles)
4. **Types**: write `src/types/api.ts` and `src/types/dashboard.ts`
5. **Hooks**: write `usePortfolio.ts` and `useReport.ts`; verify with a `console.log` in `App.tsx` before building widgets
6. **PortfolioCard**: build first — simplest widget, validates proxy + Tailwind theme
7. **ReportTable**: build next — validates data row rendering and profit coloring
8. **ProfitChart**: build last — validates Recharts integration and period toggle
9. **Wire up**: write `Widget.tsx`, `App.tsx`, and `config/dashboard.ts` to assemble the grid
10. **Cleanup**: remove Vite boilerplate (`App.css`, default CSS resets); save `PLAN.md` to `dashboard/`

---

# Verification

- Start the FastAPI service: `cd service && uvicorn app.main:app --reload`
- Start the dashboard: `cd dashboard && npm run dev`
- Open `http://localhost:5173` — all three widgets should load with data from the "moderado" portfolio
- Toggle the ProfitChart between Monthly/Yearly — chart should re-render with different data
- Change grid positions in `config/dashboard.ts` and verify widgets rearrange without any component changes
