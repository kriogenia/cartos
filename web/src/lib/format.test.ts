import { describe, expect, it } from 'vitest';
import { formatEuro, formatPercent, isNegative } from './format';

const plain = (s: string) => s.replace(/\s/g, ' ');

describe('formatEuro', () => {
  it('formats with thousands separators and two decimals', () => {
    expect(plain(formatEuro('5302.72'))).toBe('5.302,72 €');
    expect(plain(formatEuro('198000'))).toBe('198.000,00 €');
  });

  it('keeps the sign of liabilities', () => {
    expect(plain(formatEuro('-156259.47'))).toBe('-156.259,47 €');
  });
});

describe('formatPercent', () => {
  it('formats ratios with two decimals', () => {
    expect(plain(formatPercent('0.054455'))).toBe('5,45 %');
    expect(plain(formatPercent('-0.0093'))).toBe('-0,93 %');
  });

  it('shows a dash when there is no value', () => {
    expect(formatPercent(null)).toBe('—');
  });
});

describe('isNegative', () => {
  it('detects negatives only', () => {
    expect(isNegative('-0.01')).toBe(true);
    expect(isNegative('0.00')).toBe(false);
    expect(isNegative(null)).toBe(false);
  });
});
