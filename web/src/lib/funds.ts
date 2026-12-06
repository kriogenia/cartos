import type { Period, PeriodRow } from './api';

/** Pseudo fund id the API accepts for every fund pooled together. */
export const ALL_FUNDS_ID = 0;

export const PERIODS: { value: Period; label: string }[] = [
  { value: 'week', label: 'Weekly' },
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

const dayMonth = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  timeZone: 'UTC',
});

/** The Monday a weekly row starts on, e.g. "30 Nov" (week labels like 2026-W49 are hard to place). */
export const weekStartLabel = (periodStart: string): string =>
  dayMonth.format(new Date(`${periodStart}T00:00:00Z`));

/** The table caption's note on how the return of each period is measured. */
export function returnNote(period: Period): string {
  if (period === 'week') {
    return 'Return weights deposits by the days they were invested that week, so contributions do not inflate it. A week without a valuation in Bluecoins shows no market move.';
  }
  return 'Return chains monthly returns that weight deposits by the time they were invested, so contributions do not inflate it.';
}
