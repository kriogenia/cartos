import { describe, expect, it } from 'vitest';
import type { BonusOutcome, BonusProduct, MortgageBonus } from './api';
import {
  advice,
  conditionNote,
  fromSuggestion,
  newProduct,
  parseEuro,
  parsePremiums,
  parseTiers,
  formatPremiums,
  formatTiers,
  scheduleNote,
  points,
  sameSet,
  savedSelection,
  scenarios,
  toConfigInput,
  toProductDraft,
  valueLabel,
  withSelection,
  type TermsDraft,
} from './mortgageBonus';

const TERMS: TermsDraft = {
  baseRate: '4',
  bonusFrom: '2027-02-01',
  totalCap: '1',
  incomeCap: '0,5',
  insuranceCap: '',
  investmentCap: '0.3',
  bundleTiers: '',
  bundleMinPolicies: '2',
};

const product = (over: Partial<BonusProduct>): BonusProduct => ({
  id: 1,
  name: 'Home',
  group: 'insurance',
  points: '0.002',
  annual_cost: '400.00',
  cost_if_dropped: '0.00',
  always: false,
  selected: true,
  min_premium: null,
  account_id: null,
  min_balance: null,
  bundled: false,
  renewal_date: null,
  premiums: [],
  eligible: true,
  value: null,
  ...over,
});

const outcome = (kept: number[], total: string, firstYear: string): BonusOutcome => ({
  kept,
  points: '0.007',
  rate: '0.033',
  payment: '500.00',
  products_monthly: '33.33',
  monthly_total: '533.33',
  interest_to_end: total,
  products_to_end: '0.00',
  discount_to_end: '0.00',
  total_to_end: total,
  first_year_interest: firstYear,
  first_year_products: '0.00',
  first_year_total: firstYear,
  payoff_date: '2050-01-01',
});

const data = (over: Partial<MortgageBonus> = {}): MortgageBonus => ({
  account_id: 9,
  name: 'Mortgage',
  loan: null,
  terms: {
    base_rate: '0.04',
    bonus_from: '2027-02-01',
    total_cap: '0.01',
    income_cap: '0.005',
    insurance_cap: null,
    investment_cap: null,
    bundle_tiers: [],
    bundle_min_policies: 2,
  },
  products: [
    product({ id: 1, name: 'Salary', group: 'income', points: '0.005', always: true }),
    product({ id: 2, name: 'Home' }),
    product({ id: 3, name: 'Health', annual_cost: '600.00', selected: true }),
    product({ id: 4, name: 'Life', selected: false }),
  ],
  selection: outcome([1, 2, 3], '50000.00', '3000.00'),
  everything: null,
  minimum: null,
  cheapest: outcome([1, 2, 4], '48765.40', '2700.00'),
  suggestions: [],
  accounts: [],
  warnings: [],
  ...over,
});

describe('bonus forms', () => {
  it('turns percentages and points into API fractions', () => {
    const built = toConfigInput(TERMS, [
      { ...newProduct(), name: ' Home ', points: '0,20', annualCost: '407.41', minPremium: '300' },
    ]);
    expect(built).toEqual({
      config: {
        terms: {
          base_rate: '0.04',
          bonus_from: '2027-02-01',
          total_cap: '0.01',
          income_cap: '0.005',
          insurance_cap: null,
          investment_cap: '0.003',
          bundle_tiers: [],
          bundle_min_policies: 2,
        },
        products: [
          {
            name: 'Home',
            group: 'insurance',
            points: '0.002',
            annual_cost: '407.41',
            cost_if_dropped: '0',
            always: false,
            selected: true,
            min_premium: '300',
            account_id: null,
            min_balance: null,
            bundled: false,
            renewal_date: null,
            premiums: [],
          },
        ],
      },
    });
  });

  it('explains what is missing', () => {
    expect(toConfigInput({ ...TERMS, baseRate: '' }, [])).toEqual({
      error: 'Enter the rate without any bonus (in %).',
    });
    expect(toConfigInput(TERMS, [{ ...newProduct(), points: '0.1' }])).toEqual({
      error: 'Product 1: enter a name.',
    });
    expect(
      toConfigInput(TERMS, [
        { ...newProduct('investment'), name: 'Fund', points: '0.1', minBalance: '10000' },
      ]),
    ).toEqual({ error: 'Product 1: choose the account whose balance must reach the minimum.' });
  });

  it('reads products back as drafts and prefills an insurance from Bluecoins', () => {
    const draft = toProductDraft(product({ points: '0.002', cost_if_dropped: '157.50' }));
    expect(draft.points).toBe('0.2');
    expect(draft.costIfDropped).toBe('157.50');
    expect(toProductDraft(product({})).costIfDropped).toBe('');
    const s = fromSuggestion({
      name: 'Seguro',
      last_amount: '423.56',
      last_date: '2026-07-01',
      payments: 1,
    });
    expect(s).toMatchObject({
      name: 'Seguro',
      group: 'insurance',
      annualCost: '423.56',
      points: '',
    });
  });

  it('saves a tried selection, always keeping the products that are always kept', () => {
    const config = withSelection(data(), new Set([4]));
    expect(config.products.map((p) => [p.name, p.selected])).toEqual([
      ['Salary', true],
      ['Home', false],
      ['Health', false],
      ['Life', true],
    ]);
    expect(config.terms.base_rate).toBe('0.04');
  });
});

describe('bonus results', () => {
  it('knows the saved selection and compares sets', () => {
    expect([...savedSelection(data())].sort()).toEqual([1, 2, 3]);
    expect(sameSet(new Set([1, 2]), new Set([2, 1]))).toBe(true);
    expect(sameSet(new Set([1]), new Set([1, 2]))).toBe(false);
  });

  it('shows points as percentage points', () => {
    expect(points('0.009')).toBe('0.90');
    expect(points('0.0005')).toBe('0.05');
    expect(points(null)).toBe('');
  });

  it('says why a product earns nothing', () => {
    const cheap = product({ eligible: false, annual_cost: '150.00', min_premium: '200.00' });
    expect(conditionNote(cheap, new Map())).toContain('above');
    const fund = product({
      eligible: false,
      group: 'investment',
      account_id: 5,
      min_balance: '10000.00',
      min_premium: null,
    });
    expect(conditionNote(fund, new Map([[5, '6744.30']]))).toMatch(/until it reaches .*now/);
    expect(conditionNote(product({}), new Map())).toBeNull();
  });

  it('lists the choices that exist and advises the cheapest one', () => {
    expect(scenarios(data()).map((s) => s.key)).toEqual(['selection', 'cheapest']);
    const tip = advice(data());
    expect(tip).toMatch(/^Dropping Health and adding Life would save/);
    expect(tip).toMatch(/save 1\.234,60\s€ to the end/);
    const same = data({ cheapest: outcome([1, 2, 3], '50000.00', '3000.00') });
    expect(advice(same)).toBe('Your selection is already the cheapest combination.');
  });

  it('labels what a product is worth', () => {
    expect(valueLabel('312.40')).toMatch(/^keeping it saves/);
    expect(valueLabel('-210.00')).toMatch(/^dropping it saves 210/);
    expect(valueLabel('0.40')).toBe('makes no difference');
  });
});

describe('premium schedules and bundle tiers', () => {
  it('reads euro amounts in Spanish or plain format', () => {
    expect(parseEuro('1.083,74 €')).toBe('1083.74');
    expect(parseEuro('423,56')).toBe('423.56');
    expect(parseEuro('432.95')).toBe('432.95');
    expect(parseEuro('abc')).toBeNull();
  });

  it('reads rows pasted from a price table: the year first, the premium last', () => {
    const pasted = [
      '2027 140.000,00 € 140.000,00 € 140.000,00 € 140.000,00 € 70.000,00 € 407,73 € 432,95 €',
      '2026 423,56',
      '',
      '2041 140.000,00 € 1.033,40 € 1.083,74 €',
    ].join('\n');
    expect(parsePremiums(pasted)).toEqual({
      premiums: [
        { year: 2026, amount: '423.56' },
        { year: 2027, amount: '432.95' },
        { year: 2041, amount: '1083.74' },
      ],
    });
    expect(parsePremiums('2026 1\n2026 2')).toEqual({ error: '2026 appears twice.' });
    expect(parsePremiums('soon 3')).toMatchObject({
      error: expect.stringContaining('cannot read'),
    });
    expect(formatPremiums([{ year: 2026, amount: '423.56' }])).toBe('2026 423.56');
  });

  it('reads and writes discount tiers in %', () => {
    expect(parseTiers('500,01 3%\n1000.01 4')).toEqual({
      tiers: [
        { from_total: '500.01', discount: '0.03' },
        { from_total: '1000.01', discount: '0.04' },
      ],
    });
    expect(parseTiers('500')).toMatchObject({ error: expect.stringContaining('cannot read') });
    expect(formatTiers([{ from_total: '500.01', discount: '0.03' }])).toBe('500.01 3');
  });

  it('needs a renewal date for a schedule and sends bundle settings', () => {
    const life = { ...newProduct(), name: 'Life', points: '0.1', premiums: '2026 400' };
    expect(toConfigInput(TERMS, [life])).toEqual({
      error: 'Product 1: a premium schedule needs the renewal date.',
    });
    const built = toConfigInput({ ...TERMS, bundleTiers: '500,01 3' }, [
      { ...life, renewalDate: '2026-06-30', bundled: true },
    ]);
    expect(built).toMatchObject({
      config: {
        terms: {
          bundle_tiers: [{ from_total: '500.01', discount: '0.03' }],
          bundle_min_policies: 2,
        },
        products: [
          { bundled: true, renewal_date: '2026-06-30', premiums: [{ year: 2026, amount: '400' }] },
        ],
      },
    });
  });

  it('notes how far a premium rises before the loan ends', () => {
    const life = product({
      premiums: [
        { year: 2026, amount: '423.56' },
        { year: 2056, amount: '4163.08' },
        { year: 2060, amount: '5879.45' },
      ],
    });
    expect(scheduleNote(life, '2056-08-01')).toMatch(/^rises to 4\.163,08\s€ a year by 2056$/);
    expect(scheduleNote(product({}), '2056-08-01')).toBeNull();
  });
});
