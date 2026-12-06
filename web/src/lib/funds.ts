import type { Period, PeriodRow } from './api';

/** Pseudo fund id the API accepts for every fund pooled together. */
export const ALL_FUNDS_ID = 0;

export const PERIODS: { value: Period; label: string }[] = [
  { value: 'month', label: 'Monthly' },
  { value: 'quarter', label: 'Quarterly' },
  { value: 'year', label: 'Yearly' },
];

/** Newest period first, the order people read a statement in. */
export const newestFirst = (rows: PeriodRow[]): PeriodRow[] => [...rows].reverse();

type Flow = 'saveback' | 'fees';

/** Whether a flow column carries any data (a fund without saveback hides that column). */
export const hasFlow = (rows: PeriodRow[], flow: Flow): boolean =>
  rows.some((r) => Number(r[flow]) !== 0);
