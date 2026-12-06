import { describe, expect, it } from 'vitest';
import type { TreasuryPosition } from './api';
import { eventLabel, splitPositions, statusLabel } from './treasury';

const pos = (id: string, matured: boolean, matures: string, into: string | null = null) =>
  ({ id, matured, matures, reinvested_into: into }) as TreasuryPosition;

describe('treasury helpers', () => {
  it('describes the status of a position', () => {
    expect(statusLabel(pos('a', false, '2027-01-01'))).toBe('Open');
    expect(statusLabel(pos('a', true, '2026-01-01'))).toBe('Matured');
    expect(statusLabel(pos('a', true, '2026-01-01', '1.1'))).toBe('Matured, reinvested in 1.1');
  });

  it('orders open positions by maturity and matured ones newest first', () => {
    const { open, matured } = splitPositions([
      pos('late', false, '2028-05-31'),
      pos('old', true, '2025-09-05'),
      pos('soon', false, '2027-05-02'),
      pos('recent', true, '2026-09-04'),
    ]);
    expect(open.map((p) => p.id)).toEqual(['soon', 'late']);
    expect(matured.map((p) => p.id)).toEqual(['recent', 'old']);
  });

  it('labels events and passes unknown kinds through', () => {
    expect(eventLabel('coupon')).toBe('Coupon');
    expect(eventLabel('other')).toBe('other');
  });
});
