import { describe, expect, it } from 'vitest';
import type { FundProjection, ProjectionScenario } from './api';
import {
  bandSeries,
  emptyMonthsAhead,
  investedValues,
  monthsLabel,
  parseAmount,
  percentToRatio,
  ratioToPercent,
  scenarioSeries,
  valueKey,
} from './projections';

const point = (date: string, months: number, value: string, invested = '100.00') => ({
  date,
  months,
  contribution: '0.00',
  invested,
  value,
  real_value: String(Number(value) - 1),
  after_tax_value: String(Number(value) - 2),
  real_after_tax_value: String(Number(value) - 3),
});

const scenario = (name: string, rate: string | null, values: string[]): ProjectionScenario =>
  ({
    name,
    annual_return: rate,
    points: values.map((v, i) => point(i === 0 ? '2026-12-03' : `2027-0${i}-28`, i, v)),
  }) as ProjectionScenario;

describe('value modes', () => {
  it('picks the right value field', () => {
    expect(valueKey({ real: false, afterTax: false })).toBe('value');
    expect(valueKey({ real: true, afterTax: false })).toBe('real_value');
    expect(valueKey({ real: false, afterTax: true })).toBe('after_tax_value');
    expect(valueKey({ real: true, afterTax: true })).toBe('real_after_tax_value');
  });
});

describe('scenario series', () => {
  const scenarios = [
    scenario('pessimistic', '0.01', ['100', '101']),
    scenario('base', '0.03', ['100', '103']),
    scenario('optimistic', '0.05', ['100', '105']),
  ];

  it('colours the scenarios on one ordered ramp and names them with their return', () => {
    const { series, labels } = scenarioSeries(scenarios, { real: false, afterTax: false });
    expect(series.map((s) => s.color)).toEqual([
      'var(--scn-low)',
      'var(--scn-base)',
      'var(--scn-high)',
    ]);
    expect(series[1].name).toMatch(/^Base \(3,00\s?%\)$/);
    expect(series[2].values).toEqual([100, 105]);
    expect(labels).toEqual(['3 dic 2026', 'ene 27']);
  });

  it('plots the value the toggles ask for', () => {
    const plotted = (real: boolean, afterTax: boolean) =>
      scenarioSeries(scenarios, { real, afterTax }).series[1].values;
    expect(plotted(false, false)).toEqual([100, 103]);
    expect(plotted(true, false)).toEqual([99, 102]);
    expect(plotted(false, true)).toEqual([98, 101]);
    expect(plotted(true, true)).toEqual([97, 100]);
  });

  it('reads own contributions from the base scenario', () => {
    expect(investedValues(scenarios)).toEqual([100, 100]);
    expect(investedValues([])).toEqual([]);
  });

  it('has no return in the name for a total', () => {
    const { series } = scenarioSeries([scenario('base', null, ['1', '2'])], {
      real: false,
      afterTax: false,
    });
    expect(series[0].name).toBe('Base');
  });
});

describe('Monte Carlo bands', () => {
  it("start every line at today's value and align with the labels", () => {
    const fund = {
      value: '1000.00',
      bands: [
        { months: 1, p10: '1001.00', p50: '1010.00', p90: '1020.00' },
        { months: 2, p10: '1002.00', p50: '1020.00', p90: '1040.00' },
      ],
    } as unknown as FundProjection;
    const { series, labels } = bandSeries(fund, ['today', 'm1', 'm2', 'm3', 'm4']);
    expect(labels).toEqual(['today', 'm1', 'm2']);
    expect(series.map((s) => s.values)).toEqual([
      [1000, 1001, 1002],
      [1000, 1010, 1020],
      [1000, 1020, 1040],
    ]);
  });
});

describe('form helpers', () => {
  it('converts between percentages typed by a person and ratios', () => {
    expect(ratioToPercent('0.03')).toBe('3');
    expect(ratioToPercent('0.0375')).toBe('3.75');
    expect(ratioToPercent(null)).toBe('');
    expect(percentToRatio('4.5')).toBe('0.045');
    expect(percentToRatio('4,5')).toBe('0.045');
    expect(percentToRatio('3.3')).toBe('0.033');
    expect(percentToRatio('-1')).toBe('-0.01');
    expect(percentToRatio('')).toBeNull();
    expect(percentToRatio('abc')).toBeNull();
  });

  it('parses amounts', () => {
    expect(parseAmount('1500,50')).toBe('1500.50');
    expect(parseAmount(' 150 ')).toBe('150');
    expect(parseAmount('')).toBeNull();
    expect(parseAmount('x')).toBeNull();
  });
});

describe('labels and warnings', () => {
  it('describes a number of months', () => {
    expect(monthsLabel(null)).toBe('not within the horizon');
    expect(monthsLabel(0)).toBe('already reached');
    expect(monthsLabel(5)).toBe('5 months');
    expect(monthsLabel(12)).toBe('1 year');
    expect(monthsLabel(14)).toBe('1 year 2 months');
    expect(monthsLabel(30)).toBe('2 years 6 months');
  });

  it('counts months without any scheduled contribution in the next year', () => {
    const base = (contribs: string[]): FundProjection =>
      ({
        contribution_source: 'schedule',
        scenarios: [
          {
            name: 'base',
            points: [{ contribution: '0.00' }, ...contribs.map((c) => ({ contribution: c }))],
          },
        ],
      }) as unknown as FundProjection;
    expect(emptyMonthsAhead(base(['0.00', '0.00', '150.00']))).toBe(2);
    expect(emptyMonthsAhead(base(Array(12).fill('50.00')))).toBe(0);
    const plan = { ...base(['0.00']), contribution_source: 'plan' } as FundProjection;
    expect(emptyMonthsAhead(plan)).toBe(0);
  });
});
