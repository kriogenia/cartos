import type { TreasuryPosition } from './api';

export const EVENT_LABELS: Record<string, string> = {
  maturity: 'Maturity',
  coupon: 'Coupon',
  income: 'Income',
  expense: 'Expense',
};

export const eventLabel = (kind: string): string => EVENT_LABELS[kind] ?? kind;

export const TYPE_LABELS: Record<string, string> = { letra: 'Letra', bono: 'Bono' };

export function statusLabel(p: TreasuryPosition): string {
  if (!p.matured) return 'Open';
  return p.reinvested_into ? `Matured, reinvested in ${p.reinvested_into}` : 'Matured';
}

/** Open positions soonest-maturing first, then matured ones, most recent first. */
export function splitPositions(positions: TreasuryPosition[]): {
  open: TreasuryPosition[];
  matured: TreasuryPosition[];
} {
  const byDate = (a: string | null, b: string | null) => (a ?? '').localeCompare(b ?? '');
  return {
    open: positions.filter((p) => !p.matured).sort((a, b) => byDate(a.matures, b.matures)),
    matured: positions.filter((p) => p.matured).sort((a, b) => byDate(b.matures, a.matures)),
  };
}
