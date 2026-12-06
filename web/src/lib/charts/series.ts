/** Turn API data into chart inputs. Series keep their identity (and colour) across charts. */

import type { FundPerformance, PeriodRow } from '../api';
import { longDate, shortMonth } from './scale';

export interface Series {
  id: string;
  name: string;
  /** A CSS colour, normally a `var(--…)` token. */
  color: string;
  values: (number | null)[];
}

export interface Table {
  labels: string[];
  columns: { name: string; values: string[] }[];
}

/** Accent for the series the story is about; grey for context (emphasis form). */
export const ACCENT = 'var(--series-1)';
export const CONTEXT = 'var(--context)';
/** Categorical slots, in their fixed order, for series that are peers (e.g. funds). */
export const CATEGORICAL = ['var(--series-1)', 'var(--series-2)', 'var(--series-3)'];

const toNumber = (v: string | null): number | null => (v === null ? null : Number(v));

export const rowLabels = (rows: PeriodRow[]): string[] =>
  rows.map((r) => (r.partial ? `${shortMonth(r.label)}*` : shortMonth(r.label)));

/** Value (accent) against the money put in (context): the gap between them is the gain. */
export function valueVsInvested(rows: PeriodRow[]): { labels: string[]; series: Series[] } {
  return {
    labels: rowLabels(rows),
    series: [
      { id: 'value', name: 'Value', color: ACCENT, values: rows.map((r) => Number(r.value)) },
      {
        id: 'invested',
        name: 'Own contributions',
        color: CONTEXT,
        values: rows.map((r) => Number(r.invested)),
      },
    ],
  };
}

export function returnBars(rows: PeriodRow[]): { labels: string[]; values: (number | null)[] } {
  return { labels: rowLabels(rows), values: rows.map((r) => toNumber(r.period_return)) };
}

export function feeBars(rows: PeriodRow[]): { labels: string[]; values: (number | null)[] } {
  return { labels: rowLabels(rows), values: rows.map((r) => Number(r.fees)) };
}

/** Growth of 100 per fund on one shared axis; a fund is empty before its first month. */
export function growthComparison(funds: FundPerformance[]): { labels: string[]; series: Series[] } {
  const labels = [...new Set(funds.flatMap((f) => f.rows.map((r) => r.label)))].sort();
  return {
    labels: labels.map(shortMonth),
    series: funds.map((f, i) => {
      const byLabel = new Map(f.rows.map((r) => [r.label, Number(r.growth_index)]));
      return {
        id: String(f.summary.id),
        name: f.summary.name,
        color: CATEGORICAL[i % CATEGORICAL.length],
        values: labels.map((l) => byLabel.get(l) ?? null),
      };
    }),
  };
}

export interface NetWorthInput {
  date: string;
  net_worth: string;
}

/** One line; the last point is "today" and labelled with its full date. */
export function netWorthSeries(points: NetWorthInput[]): { labels: string[]; series: Series[] } {
  return {
    labels: points.map((p, i) => (i === points.length - 1 ? longDate(p.date) : shortMonth(p.date))),
    series: [
      {
        id: 'net-worth',
        name: 'Net worth',
        color: ACCENT,
        values: points.map((p) => Number(p.net_worth)),
      },
    ],
  };
}

/** Table twin of a chart: every plotted value, formatted. */
export function tableOf(
  labels: string[],
  columns: { name: string; values: (number | null)[] }[],
  format: (v: number) => string,
): Table {
  return {
    labels,
    columns: columns.map((c) => ({
      name: c.name,
      values: c.values.map((v) => (v === null ? '—' : format(v))),
    })),
  };
}
