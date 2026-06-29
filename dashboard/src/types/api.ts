export interface Portfolio {
  name: string
  creation_date: string
  currency: string
  amount: string
  investment: string
  profit: string
  profit_percent: string | null
}

export interface Profit {
  amount: string
  variance: string | null
  pct: string | null
  variance_pct: string | null
  ytd: string
  ytd_pct: string
}

export interface DataRow {
  year: number
  month: number | null
  day: number | null
  contribution: string
  charge: string
  value: string
  investment: string
  profit: Profit
}

export interface MeanRow {
  contribution: string
  charge: string
  value: string
  investment: string
  profit: Profit
}

export interface Report {
  data: DataRow[]
  aggregations: { mean: MeanRow }
  currency: string
}

export type Period = 'month' | 'year'
