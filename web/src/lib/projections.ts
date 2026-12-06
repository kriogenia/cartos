import type { FundProjection, ProjectionScenario } from './api';
import { longDate, shortMonth } from './charts/scale';
import type { Series } from './charts/series';
import { formatPercent } from './format';

export interface ValueMode {
  /** In today's money (after inflation). */
  real: boolean;
  /** After the tax selling would trigger on the gain. */
  afterTax: boolean;
}

export type ValueKey = 'value' | 'real_value' | 'after_tax_value' | 'real_after_tax_value';

export function valueKey(mode: ValueMode): ValueKey {
  if (mode.real) return mode.afterTax ? 'real_after_tax_value' : 'real_value';
  return mode.afterTax ? 'after_tax_value' : 'value';
}

export const SCENARIO_LABELS: Record<string, string> = {
  pessimistic: 'Pessimistic',
  base: 'Base',
  optimistic: 'Optimistic',
};

/** One blue ramp: lighter = lower return (ordered, so it is not categorical colour). */
export const SCENARIO_COLORS: Record<string, string> = {
  pessimistic: 'var(--scn-low)',
  base: 'var(--scn-base)',
  optimistic: 'var(--scn-high)',
};

export function pointLabels(scenarios: ProjectionScenario[]): string[] {
  const points = scenarios[0]?.points ?? [];
  return points.map((p, i) => (i === 0 ? longDate(p.date) : shortMonth(p.date)));
}

export function scenarioSeries(
  scenarios: ProjectionScenario[],
  mode: ValueMode,
): { labels: string[]; series: Series[] } {
  const key = valueKey(mode);
  return {
    labels: pointLabels(scenarios),
    series: scenarios.map((s) => ({
      id: s.name,
      name:
        s.annual_return === null
          ? (SCENARIO_LABELS[s.name] ?? s.name)
          : `${SCENARIO_LABELS[s.name] ?? s.name} (${formatPercent(s.annual_return)})`,
      color: SCENARIO_COLORS[s.name] ?? 'var(--series-1)',
      values: s.points.map((p) => Number(p[key])),
    })),
  };
}

/** Own contributions over time, for the table twin (a context column, not a chart line). */
export function investedValues(scenarios: ProjectionScenario[]): number[] {
  const base = scenarios.find((s) => s.name === 'base') ?? scenarios[0];
  return base ? base.points.map((p) => Number(p.invested)) : [];
}

/** Monte Carlo percentiles on the same label axis; month 0 is today's value for all three. */
export function bandSeries(
  fund: FundProjection,
  labels: string[],
): { labels: string[]; series: Series[] } {
  const bands = fund.bands ?? [];
  const start = Number(fund.value);
  const line = (id: string, name: string, color: string, pick: (i: number) => string): Series => ({
    id,
    name,
    color,
    values: [start, ...bands.map((_, i) => Number(pick(i)))],
  });
  return {
    labels: labels.slice(0, bands.length + 1),
    series: [
      line('p10', '10% of paths end below', SCENARIO_COLORS.pessimistic, (i) => bands[i].p10),
      line('p50', 'Median path', SCENARIO_COLORS.base, (i) => bands[i].p50),
      line('p90', '10% of paths end above', SCENARIO_COLORS.optimistic, (i) => bands[i].p90),
    ],
  };
}

/** `0.03` -> `3`, `0.0375` -> `3.75` (what a person types in a percentage field). */
export function ratioToPercent(ratio: string | null): string {
  return ratio === null ? '' : String(Number((Number(ratio) * 100).toFixed(4)));
}

/** `4.5` or `4,5` -> `0.045`; empty or invalid -> null. */
export function percentToRatio(input: string): string | null {
  const text = input.trim().replace(',', '.');
  if (text === '') return null;
  const value = Number(text);
  return Number.isFinite(value) ? String(Number((value / 100).toFixed(6))) : null;
}

/** Plain amount from a form field (`1.500,50` is not supported: use `1500.50` or `1500,50`). */
export function parseAmount(input: string): string | null {
  const text = input.trim().replace(',', '.');
  if (text === '') return null;
  return Number.isFinite(Number(text)) ? text : null;
}

export function monthsLabel(months: number | null): string {
  if (months === null) return 'not within the horizon';
  if (months === 0) return 'already reached';
  const years = Math.floor(months / 12);
  const rest = months % 12;
  const y = years > 0 ? `${years} year${years > 1 ? 's' : ''}` : '';
  const m = rest > 0 ? `${rest} month${rest > 1 ? 's' : ''}` : '';
  return [y, m].filter(Boolean).join(' ');
}

/** Months in the next year with no contribution at all: a gap in the Bluecoins schedule. */
export function emptyMonthsAhead(fund: FundProjection): number {
  if (fund.contribution_source !== 'schedule') return 0;
  const base = fund.scenarios.find((s) => s.name === 'base');
  return base ? base.points.slice(1, 13).filter((p) => Number(p.contribution) === 0).length : 0;
}
