import { describe, expect, it } from 'vitest';
import type { FundPerformance, PeriodRow } from '../api';
import { growthComparison, netWorthSeries, returnBars, tableOf, valueVsInvested } from './series';

const row = (label: string, over: Partial<PeriodRow> = {}): PeriodRow =>
  ({
    label,
    partial: false,
    value: '100.00',
    invested: '90.00',
    fees: '0.00',
    period_return: '0.01',
    growth_index: '101.00',
    ...over,
  }) as PeriodRow;

const fund = (id: number, name: string, rows: PeriodRow[]): FundPerformance =>
  ({ summary: { id, name }, period: 'month', rows }) as FundPerformance;

describe('series builders', () => {
  it('plots value in the accent and own contributions as grey context', () => {
    const { labels, series } = valueVsInvested([row('2026-01'), row('2026-02', { partial: true })]);
    expect(labels).toEqual(['ene 26', 'feb 26*']);
    expect(series.map((s) => s.id)).toEqual(['value', 'invested']);
    expect(series[0].color).toContain('series-1');
    expect(series[1].color).toContain('context');
    expect(series[0].values).toEqual([100, 100]);
  });

  it('keeps missing returns as gaps', () => {
    const bars = returnBars([row('2026-01', { period_return: null }), row('2026-02')]);
    expect(bars.values).toEqual([null, 0.01]);
  });

  it('aligns funds with different start months on one label axis', () => {
    const a = fund(1, 'A', [row('2026-01'), row('2026-02', { growth_index: '102.00' })]);
    const b = fund(2, 'B', [row('2026-02', { growth_index: '99.50' })]);
    const { labels, series } = growthComparison([a, b]);
    expect(labels).toEqual(['ene 26', 'feb 26']);
    expect(series[0].values).toEqual([101, 102]);
    expect(series[1].values).toEqual([null, 99.5]);
  });

  it('keeps a fund on its own colour slot by position', () => {
    const { series } = growthComparison([
      fund(1, 'A', [row('2026-01')]),
      fund(2, 'B', [row('2026-01')]),
    ]);
    expect(series.map((s) => s.color)).toEqual(['var(--series-1)', 'var(--series-2)']);
  });

  it('labels the last net worth point with its full date', () => {
    const { labels, series } = netWorthSeries([
      { date: '2026-01-31', net_worth: '1000.00' },
      { date: '2026-12-03', net_worth: '1500.50' },
    ]);
    expect(labels).toEqual(['ene 26', '3 dic 2026']);
    expect(series[0].values).toEqual([1000, 1500.5]);
  });

  it('builds a table twin with formatted values and dashes for gaps', () => {
    const t = tableOf(['a', 'b'], [{ name: 'X', values: [1, null] }], (v) => `${v}!`);
    expect(t).toEqual({ labels: ['a', 'b'], columns: [{ name: 'X', values: ['1!', '—'] }] });
  });
});
