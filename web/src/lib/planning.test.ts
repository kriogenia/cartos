import { describe, expect, it } from 'vitest';
import type { Planning, PlanOption, PlanResult } from './api';
import {
  advantageSeries,
  allocationRows,
  allowedOptions,
  balanceSeries,
  canHaveBonus,
  moveStep,
  ownWealth,
  activePlan,
  nextMonth,
  stepLabel,
  MAX_NOTE_LENGTH,
  toDraft,
  toInputs,
  type StepDraft,
} from './planning';

const option = (id: number, name: string, kind: string, usable = true): PlanOption =>
  ({ id, name, kind, usable, balance: '0.00', rate: null, note: null }) as PlanOption;

const OPTIONS = [
  option(1, 'Bank', 'cash'),
  option(2, 'Fund', 'fund'),
  option(3, 'Car loan', 'loan'),
  option(4, 'Mortgage', 'loan'),
  option(5, 'Broken loan', 'loan', false),
];

const month = (date: string, wealth: string, balances: Record<number, string>, alloc: string[]) =>
  ({
    date,
    wealth,
    balances,
    allocations: alloc,
    unallocated: '0.00',
    interest_earned: '1.00',
  }) as unknown as PlanResult['months'][number];

const plan = (id: number, name: string, kinds: string[] = ['loan']): PlanResult =>
  ({
    id,
    name,
    steps: kinds.map((kind, i) => ({
      kind,
      account_id: kind === 'loan' ? 3 : 1,
      account_name: kind === 'loan' ? 'Car loan' : 'Bank',
      amount: i === 0 ? '6000.00' : null,
    })),
    months: [
      month('2027-01-31', '100.00', { 1: '10.00', 2: '20.00', 3: '300.00', 4: '9000.00' }, [
        '5.00',
      ]),
      month('2027-02-28', '110.00', { 1: '11.00', 2: '21.00', 3: '250.00', 4: '8900.00' }, [
        '6.00',
      ]),
    ],
  }) as unknown as PlanResult;

describe('step editing', () => {
  it('offers only usable accounts of the right kind for each step', () => {
    const names = (k: Parameters<typeof allowedOptions>[0]) =>
      allowedOptions(k, OPTIONS).map((o) => o.name);
    expect(names('loan')).toEqual(['Car loan', 'Mortgage']);
    expect(names('min_balance')).toEqual(['Bank', 'Fund']);
    expect(names('rest')).toEqual(['Bank', 'Fund']);
    expect(names('fixed')).toEqual(['Bank', 'Fund', 'Car loan', 'Mortgage']);
  });

  it('turns drafts into API steps, with amounts only where they apply', () => {
    const drafts: StepDraft[] = [
      {
        kind: 'fixed',
        accountId: 2,
        amount: '50',
        bonus: '',
        sourceId: null,
        start: '',
        backupId: null,
        note: '',
      },
      {
        kind: 'min_balance',
        accountId: 1,
        amount: '6000,5',
        bonus: '',
        sourceId: null,
        start: '',
        backupId: null,
        note: '',
      },
      {
        kind: 'loan',
        accountId: 3,
        amount: 'ignored',
        bonus: '',
        sourceId: null,
        start: '',
        backupId: null,
        note: '',
      },
      {
        kind: 'rest',
        accountId: 2,
        amount: '',
        bonus: '',
        sourceId: null,
        start: '',
        backupId: null,
        note: '',
      },
    ];
    expect(toInputs(drafts)).toEqual({
      steps: [
        { kind: 'fixed', account_id: 2, amount: '50' },
        { kind: 'min_balance', account_id: 1, amount: '6000.5' },
        { kind: 'loan', account_id: 3, amount: null },
        { kind: 'rest', account_id: 2, amount: null },
      ],
    });
  });

  it('sends a bonus only for a fixed amount into cash or a fund', () => {
    const fixed = (accountId: number, bonus: string): StepDraft => ({
      kind: 'fixed',
      accountId,
      amount: '50',
      bonus,
      sourceId: null,
      start: '',
      backupId: null,
      note: '',
    });
    expect(toInputs([fixed(2, '12,17')], OPTIONS)).toEqual({
      steps: [{ kind: 'fixed', account_id: 2, amount: '50', bonus: '12.17' }],
    });
    // Blank bonus: nothing is sent. A loan cannot earn one, so a stale value is dropped.
    expect(toInputs([fixed(2, ' ')], OPTIONS)).toEqual({
      steps: [{ kind: 'fixed', account_id: 2, amount: '50' }],
    });
    expect(toInputs([fixed(3, '5')], OPTIONS)).toEqual({
      steps: [{ kind: 'fixed', account_id: 3, amount: '50' }],
    });
    const bad = toInputs([fixed(2, '-1')], OPTIONS);
    expect('error' in bad && bad.error).toMatch(/bonus/);
    expect(canHaveBonus('fixed', OPTIONS[1])).toBe(true);
    expect(canHaveBonus('min_balance', OPTIONS[1])).toBe(false);
    expect(canHaveBonus('fixed', OPTIONS[2])).toBe(false);
  });

  it('mentions the bonus in a step description', () => {
    const step = { kind: 'fixed', account_name: 'Fund', amount: '50.00', bonus: '12.00' };
    expect(stepLabel(step as PlanResult['steps'][number])).toMatch(/50.*a month.*12.*bonus/);
  });

  it('builds a transfer: it needs a source, and an empty amount moves everything', () => {
    const move = (over: Partial<StepDraft>): StepDraft => ({
      kind: 'transfer',
      accountId: 3,
      sourceId: 2,
      start: '',
      amount: '',
      bonus: '',
      backupId: null,
      note: '',
      ...over,
    });
    expect(toInputs([move({})], OPTIONS)).toEqual({
      steps: [{ kind: 'transfer', account_id: 3, amount: null, source_id: 2 }],
    });
    expect(toInputs([move({ amount: '500,5', start: '2027-03-01' })], OPTIONS)).toEqual({
      steps: [
        { kind: 'transfer', account_id: 3, amount: '500.5', source_id: 2, start: '2027-03-01' },
      ],
    });
    const noSource = toInputs([move({ sourceId: null })], OPTIONS);
    expect('error' in noSource && noSource.error).toMatch(/take the money from/);
    expect('error' in toInputs([move({ amount: '-1' })], OPTIONS)).toBe(true);
  });

  it('offers cash, funds and loans as destinations of a transfer', () => {
    const names = allowedOptions('transfer', OPTIONS).map((o) => o.name);
    expect(names).toEqual(['Bank', 'Fund', 'Car loan', 'Mortgage']);
  });

  it('describes a transfer', () => {
    const label = (amount: string | null) =>
      stepLabel({
        kind: 'transfer',
        account_name: 'Car loan',
        source_name: 'Fund',
        amount,
      } as PlanResult['steps'][number]);
    expect(label(null)).toBe('All of Fund to Car loan');
    expect(label('500.00')).toMatch(/500.*from Fund to Car loan/);
  });

  it('explains what is missing', () => {
    expect(
      toInputs([
        {
          kind: 'rest',
          accountId: null,
          amount: '',
          bonus: '',
          sourceId: null,
          start: '',
          backupId: null,
          note: '',
        },
      ]),
    ).toEqual({
      error: 'Step 1: choose an account.',
    });
    const noAmount = toInputs([
      {
        kind: 'fixed',
        accountId: 1,
        amount: '',
        bonus: '',
        sourceId: null,
        start: '',
        backupId: null,
        note: '',
      },
    ]);
    expect('error' in noAmount && noAmount.error).toMatch(/Step 1: enter amount a month/);
    const negative = toInputs([
      {
        kind: 'min_balance',
        accountId: 1,
        amount: '-5',
        bonus: '',
        sourceId: null,
        start: '',
        backupId: null,
        note: '',
      },
    ]);
    expect('error' in negative).toBe(true);
    expect(toInputs([])).toEqual({ steps: [] });
  });

  it('reads a saved step back into a draft', () => {
    expect(toDraft({ kind: 'min_balance', account_id: 1, amount: '6000.00' })).toEqual({
      kind: 'min_balance',
      accountId: 1,
      amount: '6000.00',
      bonus: '',
      sourceId: null,
      start: '',
      backupId: null,
      note: '',
    });
    expect(toDraft({ kind: 'fixed', account_id: 2, amount: '50', bonus: '12.00' }).bonus).toBe(
      '12.00',
    );
    expect(toDraft({ kind: 'rest', account_id: 2, amount: null }).amount).toBe('');
  });

  it('keeps a trimmed note, drops a blank one and rejects a long one', () => {
    const rest = (note: string): StepDraft => ({
      kind: 'rest',
      accountId: 2,
      amount: '',
      bonus: '',
      sourceId: null,
      start: '',
      backupId: null,
      note,
    });
    expect(toInputs([rest('  Index fund, long term '), rest('   ')])).toEqual({
      steps: [
        { kind: 'rest', account_id: 2, amount: null, note: 'Index fund, long term' },
        { kind: 'rest', account_id: 2, amount: null },
      ],
    });
    expect(toInputs([rest('x'.repeat(MAX_NOTE_LENGTH + 1))])).toEqual({
      error: `Step 1: keep the note under ${MAX_NOTE_LENGTH} characters.`,
    });
    expect(toDraft({ kind: 'rest', account_id: 2, amount: null, note: 'Why' }).note).toBe('Why');
    expect(toDraft({ kind: 'rest', account_id: 2, amount: null, note: null }).note).toBe('');
  });

  it('moves steps without mutating and ignores moves off the ends', () => {
    const items = ['a', 'b', 'c'];
    expect(moveStep(items, 1, -1)).toEqual(['b', 'a', 'c']);
    expect(moveStep(items, 1, 1)).toEqual(['a', 'c', 'b']);
    expect(moveStep(items, 0, -1)).toBe(items);
    expect(moveStep(items, 2, 1)).toBe(items);
    expect(items).toEqual(['a', 'b', 'c']);
  });

  it('describes a step in one line', () => {
    const base = { account_id: 1, account_name: 'TradeRepublic' };
    expect(stepLabel({ ...base, kind: 'fixed', amount: '50.00' })).toMatch(
      /^TradeRepublic: 50,00\s€ a month$/,
    );
    expect(stepLabel({ ...base, kind: 'min_balance', amount: '6000.00' })).toMatch(
      /up to 6\.000,00\s€$/,
    );
    expect(stepLabel({ ...base, kind: 'loan', amount: null })).toBe(
      'Extra payments to TradeRepublic',
    );
    expect(stepLabel({ ...base, kind: 'rest', amount: null })).toBe('The rest to TradeRepublic');
  });
});

describe('chart data', () => {
  const ranked = (id: number, name: string, wealth: [string, string], rank: number): PlanResult =>
    ({
      ...plan(id, name),
      summary: { rank },
      months: [
        month('2027-01-31', wealth[0], {}, ['0']),
        month('2027-02-28', wealth[1], {}, ['0']),
      ],
    }) as unknown as PlanResult;

  const cash = ranked(0, 'Keep it as cash', ['100.00', '100.00'], 0);
  const a = ranked(1, 'A', ['100.00', '130.00'], 1);
  const b = ranked(2, 'B', ['100.00', '110.00'], 2);

  it('plots each plan against keeping the cash, keeping its own colour', () => {
    const { labels, series, hidden, baselineName } = advantageSeries([a, b], cash, 'cash');
    expect(labels).toEqual(['ene 27', 'feb 27']);
    expect(baselineName).toBe('Keep it as cash');
    expect(series.map((s) => s.name)).toEqual(['A', 'B']);
    expect(series[0].values).toEqual([0, 30]);
    expect(series[1].values).toEqual([0, 10]);
    expect(series[0].color).toBe('var(--series-1)');
    expect(series[1].color).toBe('var(--series-2)');
    expect(hidden).toBe(0);
  });

  it('plots the other plans against the best one, and the colours do not shift', () => {
    const { series, baselineName } = advantageSeries([a, b], cash, 'best');
    expect(baselineName).toBe('A');
    expect(series.map((s) => s.name)).toEqual(['B']);
    expect(series[0].values).toEqual([0, -20]);
    expect(series[0].color).toBe('var(--series-2)'); // B is still the second plan
    expect(advantageSeries([a], cash, 'best').series).toEqual([]);
    expect(advantageSeries([], null, 'cash').series).toEqual([]);
  });

  it('caps the lines at six plans and says how many were left out', () => {
    const many = Array.from({ length: 8 }, (_, i) => ranked(i + 1, `P${i}`, ['1', '2'], i + 1));
    const { series, hidden } = advantageSeries(many, cash, 'cash');
    expect(series).toHaveLength(6);
    expect(hidden).toBe(2);
  });

  it('splits balances into cash-and-loans and funds, with loans only if paid extra', () => {
    const p = plan(1, 'A', ['loan']);
    const cashAndLoans = balanceSeries(p, OPTIONS, 'cash-and-loans');
    expect(cashAndLoans.series.map((s) => s.name)).toEqual(['Bank', 'Car loan (owed)']);
    expect(cashAndLoans.series[1].values).toEqual([300, 250]);
    expect(balanceSeries(p, OPTIONS, 'funds').series.map((s) => s.name)).toEqual(['Fund']);
    const noLoan = balanceSeries(plan(2, 'B', ['rest']), OPTIONS, 'cash-and-loans');
    expect(noLoan.series.map((s) => s.name)).toEqual(['Bank']);
  });

  it('never repeats a colour inside one chart', () => {
    const many: PlanOption[] = Array.from({ length: 6 }, (_, i) => option(i + 1, `C${i}`, 'cash'));
    const balances = Object.fromEntries(many.map((o) => [o.id, '1.00']));
    const p = { ...plan(1, 'A', ['rest']), months: [month('2027-01-31', '0', balances, ['0'])] };
    const colors = balanceSeries(p as PlanResult, many, 'cash-and-loans').series.map(
      (s) => s.color,
    );
    expect(new Set(colors).size).toBe(6);
  });

  it('lists the first months of allocations', () => {
    const rows = allocationRows(plan(1, 'A'), 1);
    expect(rows).toEqual([{ month: 'ene 27', amounts: [5], aside: 0, interest: 1 }]);
    expect(allocationRows(plan(1, 'A'))).toHaveLength(2);
  });
});

describe('nextMonth', () => {
  const data = (surplus: string, rank = 1) =>
    ({
      settings: { monthly_surplus: surplus },
      plans: [
        {
          name: 'Mine',
          summary: { rank },
          steps: [
            { kind: 'min_balance', account_id: 1, account_name: 'Bank', amount: '6000.00' },
            { kind: 'loan', account_id: 3, account_name: 'Car loan', amount: null },
            { kind: 'rest', account_id: 2, account_name: 'Fund', amount: null },
          ],
          months: [
            {
              date: '2026-12-31',
              allocations: ['0.00', '1186.24', '0.00'],
              regular_payments: '864.59',
              unallocated: '0.00',
              shortfall: '0.00',
            },
          ],
        },
      ],
    }) as unknown as Planning;

  it('lists what the best plan puts where this month, skipping zero moves', () => {
    expect(nextMonth(data('2050'))).toMatchObject({
      planName: 'Mine',
      surplus: '2050',
      moves: [{ label: 'Extra payment to Car loan', amount: '1186.24' }],
    });
  });

  it('shows nothing without a surplus or a best plan', () => {
    expect(nextMonth(data('0'))).toBeNull();
    expect(nextMonth(data('2050', 2))).toBeNull();
  });
});

describe('inflows and the plan you follow', () => {
  const move = (over: Partial<StepDraft>): StepDraft => ({
    kind: 'inflow',
    accountId: 3,
    sourceId: null,
    start: '2027-02-01',
    backupId: 1,
    amount: '2000',
    bonus: '',
    note: '',
    ...over,
  });

  it('builds an inflow: it needs a date, and the backup only goes with a loan', () => {
    expect(toInputs([move({})], OPTIONS)).toEqual({
      steps: [{ kind: 'inflow', account_id: 3, amount: '2000', start: '2027-02-01', backup_id: 1 }],
    });
    // Money into a bank account has no leftover, so a stale backup is not sent.
    expect(toInputs([move({ accountId: 1 })], OPTIONS)).toEqual({
      steps: [{ kind: 'inflow', account_id: 1, amount: '2000', start: '2027-02-01' }],
    });
    const noDate = toInputs([move({ start: '' })], OPTIONS);
    expect('error' in noDate && noDate.error).toMatch(/date the money arrives/);
    expect('error' in toInputs([move({ amount: '' })], OPTIONS)).toBe(true);
    expect(allowedOptions('inflow', OPTIONS).map((o) => o.name)).toEqual([
      'Bank',
      'Fund',
      'Car loan',
      'Mortgage',
    ]);
  });

  it('describes an inflow', () => {
    const label = stepLabel({
      kind: 'inflow',
      account_name: 'Car loan',
      amount: '2000.00',
      start: '2027-02-01',
    } as PlanResult['steps'][number]);
    expect(label).toMatch(/2.*000.*arriving feb 2027 into Car loan/);
  });

  const withPlans = (active: number | null) =>
    ({
      settings: { monthly_surplus: '100', active_plan_id: active },
      plans: [
        { id: 1, name: 'Best', summary: { rank: 1 }, steps: [], months: [] },
        { id: 2, name: 'Mine', summary: { rank: 2 }, steps: [], months: [] },
      ],
    }) as unknown as Planning;

  it('follows the plan you chose, else the best-ranked, even if the choice was deleted', () => {
    expect(activePlan(withPlans(2))?.name).toBe('Mine');
    expect(activePlan(withPlans(null))?.name).toBe('Best');
    expect(activePlan(withPlans(99))?.name).toBe('Best');
    expect(activePlan({ settings: {}, plans: [] } as unknown as Planning)).toBeNull();
  });
});

describe('advantage without outside money', () => {
  it('does not count an expected inflow as a gain', () => {
    const month = (wealth: string, inflows: string) => ({ date: '2027-01-31', wealth, inflows });
    const withInflow = {
      months: [month('1100.00', '1000.00'), month('1110.00', '0.00')],
    } as unknown as PlanResult;
    expect(ownWealth(withInflow)).toEqual([100, 110]);
    const reference = { months: [month('0.00', '0'), month('0.00', '0')] } as unknown as PlanResult;
    const { series } = advantageSeries([{ ...withInflow, id: 1, name: 'A' }], reference, 'cash');
    expect(series[0].values).toEqual([100, 110]);
  });
});
