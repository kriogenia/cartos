import { describe, expect, it } from 'vitest';
import type { AccountPosition } from './api';
import { composition, groupAccounts, kindLabel } from './overview';

const acc = (name: string, group: string, balance: string): AccountPosition => ({
  id: 1,
  name,
  kind: 'bank',
  group,
  currency: 'EUR',
  balance,
});

describe('overview helpers', () => {
  it('groups accounts keeping order', () => {
    const g = groupAccounts([
      acc('a', 'asset', '1'),
      acc('m', 'liability', '-2'),
      acc('b', 'asset', '3'),
    ]);
    expect(g.assets.map((a) => a.name)).toEqual(['a', 'b']);
    expect(g.liabilities.map((a) => a.name)).toEqual(['m']);
  });

  it('scales composition bars to the largest absolute total', () => {
    const bars = composition([
      { kind: 'property', total: '200000' },
      { kind: 'mortgage', total: '-100000' },
    ]);
    expect(bars.map((b) => b.width)).toEqual([100, 50]);
    expect(bars.map((b) => b.negative)).toEqual([false, true]);
  });

  it('handles an all-zero composition', () => {
    expect(composition([{ kind: 'bank', total: '0' }])[0].width).toBe(0);
    expect(composition([])).toEqual([]);
  });

  it('labels known kinds and passes unknown ones through', () => {
    expect(kindLabel('investment')).toBe('Investments');
    expect(kindLabel('weird')).toBe('weird');
  });
});
