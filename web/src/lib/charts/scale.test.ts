import { describe, expect, it } from 'vitest';
import {
  axisFormatter,
  barPath,
  endLabelWidth,
  labelsCollide,
  longDate,
  monthYear,
  nearestIndex,
  niceDomain,
  niceTicks,
  scaleLinear,
  shortMonth,
  tickIndices,
} from './scale';

describe('ticks and domains', () => {
  it('produces clean ticks covering the data', () => {
    expect(niceTicks(0, 100, 5)).toEqual([0, 20, 40, 60, 80, 100]);
    const t = niceTicks(5238.9, 6744.3, 5);
    expect(t[0]).toBeLessThanOrEqual(5238.9);
    expect(t[t.length - 1]).toBeGreaterThanOrEqual(6744.3);
    expect(t.every((v) => v % 250 === 0 || v % 500 === 0 || v % 200 === 0)).toBe(true);
  });

  it('handles a flat series and non-finite input', () => {
    expect(niceTicks(5, 5).length).toBeGreaterThan(1);
    expect(niceTicks(NaN, 1)).toEqual([]);
  });

  it('includes zero when asked', () => {
    expect(niceDomain([120, 180], true)[0]).toBe(0);
    expect(niceDomain([120, 180], false)[0]).toBeGreaterThan(0);
    expect(niceDomain([-30, 80], false)[0]).toBeLessThanOrEqual(-30);
    expect(niceDomain([], false)).toEqual([0, 1]);
  });

  it('maps a domain to a range, including an inverted range for y', () => {
    const y = scaleLinear([0, 100], [200, 0]);
    expect(y(0)).toBe(200);
    expect(y(100)).toBe(0);
    expect(y(25)).toBe(150);
  });
});

describe('formatting', () => {
  it('uses full numbers below 10,000 and compact ones above, one style per axis', () => {
    const small = axisFormatter([0, 2500, 5000]);
    expect(small(5000).replace(/\s/g, '')).toBe('5.000');
    const big = axisFormatter([0, 100000, 200000]);
    expect(big(200000)).toMatch(/200\s?mil/);
  });

  it('keeps the decimals a tick needs so 2.5 never reads as 3', () => {
    expect(axisFormatter([0, 2.5, 5, 7.5, 10])(2.5)).toBe('2,5');
    expect(axisFormatter([0, 2.5, 5, 7.5, 10])(10)).toBe('10,0');
    expect(axisFormatter([98, 100.5, 103])(100.5)).toBe('100,5');
    expect(axisFormatter([0, 0.25, 0.5])(0.25)).toBe('0,25');
    expect(axisFormatter([0, 5, 10])(5)).toBe('5');
  });

  it('shortens months and long dates', () => {
    expect(shortMonth('2026-03')).toBe('mar 26');
    expect(shortMonth('2026-03-31')).toBe('mar 26');
    expect(shortMonth('2026-Q1')).toBe('2026-Q1');
    expect(shortMonth('2026')).toBe('2026');
    expect(longDate('2026-12-03')).toBe('3 dic 2026');
    expect(monthYear('2056-08-01')).toBe('ago 2056');
    expect(monthYear('nonsense')).toBe('nonsense');
  });
});

describe('x positions', () => {
  it('picks evenly spaced tick indices including both ends', () => {
    expect(tickIndices(5, 8)).toEqual([0, 1, 2, 3, 4]);
    const picked = tickIndices(30, 6);
    expect(picked[0]).toBe(0);
    expect(picked[picked.length - 1]).toBe(29);
    expect(picked.length).toBeLessThanOrEqual(6);
    expect(tickIndices(0, 6)).toEqual([]);
  });

  it('finds the nearest position', () => {
    expect(nearestIndex(41, [0, 20, 40, 60])).toBe(2);
    expect(nearestIndex(-100, [0, 20])).toBe(0);
    expect(nearestIndex(500, [0, 20])).toBe(1);
  });
});

describe('barPath', () => {
  it('is square at the baseline and rounded at the data end (up)', () => {
    const d = barPath(10, 20, 100, 40, 4);
    expect(d.startsWith('M10,100V44')).toBe(true); // straight up from the baseline corner
    expect(d).toContain('Q10,40 14,40'); // rounded top-left
    expect(d.endsWith('V100Z')).toBe(true);
  });

  it('rounds the bottom for negative values', () => {
    const d = barPath(10, 20, 100, 160, 4);
    expect(d.startsWith('M10,100V156')).toBe(true);
    expect(d).toContain('Q10,160 14,160');
  });

  it('shrinks the radius for tiny bars and draws nothing for zero', () => {
    expect(barPath(0, 20, 100, 99, 4)).toContain('Q0,99 1,99');
    expect(barPath(0, 20, 100, 100)).toBe('');
  });
});

describe('labelsCollide', () => {
  it('detects labels that are too close', () => {
    expect(labelsCollide([10, 18, 90])).toBe(true);
    expect(labelsCollide([10, 40, 90])).toBe(false);
    expect(labelsCollide([])).toBe(false);
  });
});

describe('endLabelWidth', () => {
  it('reserves enough room for the longest label, within limits', () => {
    expect(endLabelWidth(['6.000,00 €'])).toBe(90); // 10 chars
    expect(endLabelWidth(['177.488,72 €'])).toBe(105); // 12 chars: does not get cut off
    expect(endLabelWidth([])).toBe(76);
    expect(endLabelWidth(['x'.repeat(40)])).toBe(150);
  });
});
