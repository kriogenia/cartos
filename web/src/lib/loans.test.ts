import { describe, expect, it } from 'vitest';
import type { Loan, PaymentRow, PlanResult } from './api';
import {
  balanceSeries,
  dateLabel,
  planForLoan,
  planYearly,
  progress,
  sourceLabel,
  termLabel,
  yearlySummary,
} from './loans';

const row = (date: string, interest: string, principal: string, balance: string, extra = '0.00') =>
  ({ date, interest, principal, balance, extra }) as PaymentRow;

const loan = (whatIf: boolean): Loan =>
  ({
    outstanding: '300.00',
    baseline: {
      rows: [
        row('2027-01-01', '0.00', '100.00', '200.00'),
        row('2027-02-01', '0.00', '100.00', '100.00'),
        row('2027-03-01', '0.00', '100.00', '0.00'),
      ],
    },
    what_if: whatIf
      ? {
          scenario: {
            rows: [
              row('2027-01-01', '0.00', '100.00', '150.00', '50.00'),
              row('2027-02-01', '0.00', '100.00', '0.00', '50.00'),
            ],
          },
        }
      : null,
  }) as unknown as Loan;

describe('loan helpers', () => {
  it('rolls monthly rows into years, counting extra payments as principal', () => {
    const years = yearlySummary([
      row('2026-12-01', '10.00', '90.00', '910.00'),
      row('2027-01-01', '9.10', '90.90', '819.10', '10.00'),
      row('2027-02-01', '8.00', '92.00', '727.10'),
    ]);
    expect(years).toEqual([
      { year: 2026, payments: 1, interest: 10, principal: 90, endBalance: 910 },
      { year: 2027, payments: 2, interest: 17.1, principal: 192.9, endBalance: 727.1 },
    ]);
  });

  it('plots the projection from today when the loan has no history yet', () => {
    const { labels, series } = balanceSeries(loan(false));
    expect(labels).toEqual(['today', 'ene 27', 'feb 27', 'mar 27']);
    expect(series).toHaveLength(1);
    expect(series[0].values).toEqual([300, 200, 100, 0]);
    expect(series[0].color).toContain('series-1');
  });

  it('starts at the month the loan was opened and joins the plan at today', () => {
    const opened = {
      ...loan(false),
      history: [
        { date: '2026-11-30', balance: '500.00' },
        { date: '2026-12-31', balance: '300.00' },
      ],
    } as unknown as Loan;
    const { labels, series } = balanceSeries(opened);
    expect(labels).toEqual(['nov 26', 'dic 26', 'ene 27', 'feb 27', 'mar 27']);
    expect(series.map((s) => s.name)).toEqual(['Actual', 'As planned']);
    expect(series[0].values).toEqual([500, 300, null, null, null]);
    expect(series[1].values).toEqual([null, 300, 200, 100, 0]);
    expect(series[1].color).toContain('context');
  });

  it('greys the plan and accents the what-if, which reads 0 once repaid', () => {
    const { series } = balanceSeries(loan(true));
    expect(series.map((s) => s.name)).toEqual(['As planned', 'With your extra payments']);
    expect(series[0].color).toContain('context');
    expect(series[1].values).toEqual([300, 150, 0, 0]);
  });

  const bestPlan = (steps: { kind: string; account_id: number }[]): PlanResult =>
    ({
      name: 'Mine',
      steps,
      months: [
        { date: '2027-01-31', balances: { 7: '150.00' }, loan_interests: { 7: '2.00' } },
        { date: '2027-02-28', balances: { 7: '0.00' }, loan_interests: { 7: '1.00' } },
        { date: '2027-03-31', balances: { 7: '0.00' }, loan_interests: {} },
      ],
    }) as unknown as PlanResult;

  it('adds the best plan to the chart only when it pays that loan extra', () => {
    const plan = bestPlan([{ kind: 'loan', account_id: 7 }]);
    expect(planForLoan(plan, 7)).toBe(plan);
    expect(planForLoan(plan, 8)).toBeNull();
    expect(planForLoan(bestPlan([{ kind: 'rest', account_id: 7 }]), 7)).toBeNull();
    expect(planForLoan(null, 7)).toBeNull();
    const { series } = balanceSeries({ ...loan(false), id: 7 } as Loan, plan);
    expect(series.map((s) => s.name)).toEqual(['As planned', 'Best plan: Mine']);
    expect(series[1].values).toEqual([300, 150, 0, 0]);
  });

  it('rolls the plan into years: its interest, and principal including extras', () => {
    const plan = bestPlan([{ kind: 'loan', account_id: 7 }]);
    // 300 owed: 150 repaid in January and 150 in February; March has nothing left to charge.
    expect(planYearly(plan, 7, '300.00')).toEqual([
      { year: 2027, payments: 2, interest: 3, principal: 300, endBalance: 0 },
    ]);
  });

  it('splits what is paid and what is left into principal and interest', () => {
    const owed = {
      outstanding: '600.00',
      principal_paid: '400.00',
      interest_paid: '50.00',
      baseline: { repaid: true, total_interest: '50.00' },
    } as unknown as Loan;
    const p = progress(owed);
    expect(p.paid).toBe(450);
    expect(p.total).toBe(1100);
    expect(p.segments.map((s) => [s.key, s.amount])).toEqual([
      ['principal-paid', 400],
      ['interest-paid', 50],
      ['principal-left', 600],
      ['interest-left', 50],
    ]);
    expect(p.segments.reduce((sum, s) => sum + s.share, 0)).toBeCloseTo(100);
    const open = { ...owed, baseline: null } as unknown as Loan;
    expect(progress(open).segments[3].amount).toBe(0);
  });

  it('shows month and year, or a dash', () => {
    expect(dateLabel('2056-08-01')).toBe('ago 2056');
    expect(dateLabel(null)).toBe('—');
  });

  it('describes sources and terms', () => {
    expect(sourceLabel('bluecoins')).toMatch(/Bluecoins/);
    expect(sourceLabel('estimate')).toMatch(/maturity/);
    expect(sourceLabel(null)).toBe('unknown');
    expect(sourceLabel('other')).toBe('other');
    expect(termLabel(356)).toBe('29 years 8 months');
    expect(termLabel(12)).toBe('1 year');
    expect(termLabel(5)).toBe('5 months');
    expect(termLabel(0)).toBe('0 months');
  });
});
