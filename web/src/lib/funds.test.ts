import { describe, expect, it } from 'vitest';
import type { PeriodRow } from './api';
import { hasFlow, newestFirst, PERIODS, returnNote, weekStartLabel } from './funds';

const row = (label: string, saveback = '0.00', fees = '0.00'): PeriodRow =>
  ({ label, saveback, fees }) as PeriodRow;

describe('fund table helpers', () => {
  it('orders rows newest first without mutating the input', () => {
    const rows = [row('2026-01'), row('2026-02')];
    expect(newestFirst(rows).map((r) => r.label)).toEqual(['2026-02', '2026-01']);
    expect(rows.map((r) => r.label)).toEqual(['2026-01', '2026-02']);
  });

  it('detects flow columns with data', () => {
    expect(hasFlow([row('a'), row('b', '12.15')], 'saveback')).toBe(true);
    expect(hasFlow([row('a'), row('b')], 'saveback')).toBe(false);
    expect(hasFlow([row('a', '0.00', '8.23')], 'fees')).toBe(true);
  });
});

describe('weekly rows', () => {
  it('offers weeks first and names the Monday a week starts on', () => {
    expect(PERIODS.map((p) => p.value)).toEqual(['week', 'month', 'quarter', 'year']);
    expect(weekStartLabel('2026-11-30')).toBe('30 Nov');
    expect(weekStartLabel('2027-01-04')).toBe('4 Jan');
  });

  it('explains that a week without a valuation shows no market move', () => {
    expect(returnNote('week')).toContain('without a valuation');
    expect(returnNote('month')).toContain('chains monthly returns');
  });
});
