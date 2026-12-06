import type {
  BonusConfigInput,
  BonusOutcome,
  BonusProduct,
  BonusProductInput,
  InsuranceSuggestion,
  MortgageBonus,
} from './api';
import { formatEuro } from './format';
import { parseAmount, percentToRatio, ratioToPercent } from './projections';

export type BonusGroup = BonusProductInput['group'];

export const GROUPS: { value: BonusGroup; label: string }[] = [
  { value: 'income', label: 'Income and payments' },
  { value: 'insurance', label: 'Insurance' },
  { value: 'investment', label: 'Investment' },
];

export const groupLabel = (group: string): string =>
  GROUPS.find((g) => g.value === group)?.label ?? group;

/** Rates are fractions in the API (0.032); people read and type percentage points (3.20). */
export const points = (ratio: string | null): string =>
  ratio === null ? '' : `${Number((Number(ratio) * 100).toFixed(2)).toFixed(2)}`;

/** The terms form: rates in % and caps in percentage points, as text until saved. */
export interface TermsDraft {
  baseRate: string;
  bonusFrom: string;
  totalCap: string;
  incomeCap: string;
  insuranceCap: string;
  investmentCap: string;
  /** One tier per line: "from total  discount %", e.g. "500,01 3". */
  bundleTiers: string;
  bundleMinPolicies: string;
}

export interface ProductDraft {
  name: string;
  group: BonusGroup;
  /** Percentage points, e.g. "0.20". */
  points: string;
  annualCost: string;
  costIfDropped: string;
  always: boolean;
  selected: boolean;
  minPremium: string;
  accountId: number | null;
  minBalance: string;
  bundled: boolean;
  renewalDate: string;
  /** One policy year per line: "2027 432,95" (rows pasted from a policy's price table work). */
  premiums: string;
}

export const emptyTerms = (): TermsDraft => ({
  baseRate: '',
  bonusFrom: '',
  totalCap: '',
  incomeCap: '',
  insuranceCap: '',
  investmentCap: '',
  bundleTiers: '',
  bundleMinPolicies: '2',
});

export function toTermsDraft(data: MortgageBonus): TermsDraft {
  const t = data.terms;
  if (t === null) return emptyTerms();
  return {
    baseRate: ratioToPercent(t.base_rate),
    bonusFrom: t.bonus_from,
    totalCap: ratioToPercent(t.total_cap),
    incomeCap: ratioToPercent(t.income_cap ?? null),
    insuranceCap: ratioToPercent(t.insurance_cap ?? null),
    investmentCap: ratioToPercent(t.investment_cap ?? null),
    bundleTiers: formatTiers(t.bundle_tiers ?? []),
    bundleMinPolicies: String(t.bundle_min_policies ?? 2),
  };
}

export const toProductDraft = (p: BonusProduct): ProductDraft => ({
  name: p.name,
  group: p.group,
  points: ratioToPercent(p.points ?? null),
  annualCost: p.annual_cost ?? '',
  costIfDropped: p.cost_if_dropped && Number(p.cost_if_dropped) !== 0 ? p.cost_if_dropped : '',
  always: p.always ?? false,
  selected: p.selected ?? true,
  minPremium: p.min_premium ?? '',
  accountId: p.account_id ?? null,
  minBalance: p.min_balance ?? '',
  bundled: p.bundled ?? false,
  renewalDate: p.renewal_date ?? '',
  premiums: formatPremiums(p.premiums ?? []),
});

export const newProduct = (group: BonusGroup = 'insurance'): ProductDraft => ({
  name: '',
  group,
  points: '',
  annualCost: '',
  costIfDropped: '',
  always: false,
  selected: true,
  minPremium: '',
  accountId: null,
  minBalance: '',
  bundled: false,
  renewalDate: '',
  premiums: '',
});

/** An insurance seen in Bluecoins, with its last payment as the yearly premium to check. */
export const fromSuggestion = (s: InsuranceSuggestion): ProductDraft => ({
  ...newProduct('insurance'),
  name: s.name,
  annualCost: s.last_amount,
});

type Built = { config: BonusConfigInput } | { error: string };

/** Turn the forms into what the API takes, or explain what is missing. */
export function toConfigInput(terms: TermsDraft, drafts: ProductDraft[]): Built {
  const baseRate = percentToRatio(terms.baseRate);
  if (baseRate === null) return { error: 'Enter the rate without any bonus (in %).' };
  if (terms.bonusFrom === '') return { error: 'Enter the date of the first bonified payment.' };
  const totalCap = percentToRatio(terms.totalCap);
  if (totalCap === null) return { error: 'Enter the maximum bonus (in percentage points).' };
  const optionalCap = (text: string) => (text.trim() === '' ? null : percentToRatio(text));
  const products: BonusProductInput[] = [];
  for (const [i, d] of drafts.entries()) {
    const label = `Product ${i + 1}`;
    if (d.name.trim() === '') return { error: `${label}: enter a name.` };
    const pts = percentToRatio(d.points);
    if (pts === null) return { error: `${label}: enter the points it earns.` };
    const amount = (text: string) => (text.trim() === '' ? null : parseAmount(text));
    const premiums = parsePremiums(d.premiums);
    if ('error' in premiums) return { error: `${label}: ${premiums.error}` };
    if (premiums.premiums.length && d.renewalDate === '') {
      return { error: `${label}: a premium schedule needs the renewal date.` };
    }
    const minBalance = amount(d.minBalance);
    if (minBalance !== null && d.accountId === null) {
      return { error: `${label}: choose the account whose balance must reach the minimum.` };
    }
    const product: BonusProductInput = {
      name: d.name.trim(),
      group: d.group,
      points: pts,
      annual_cost: amount(d.annualCost) ?? '0',
      cost_if_dropped: amount(d.costIfDropped) ?? '0',
      always: d.always,
      selected: d.always || d.selected,
      min_premium: amount(d.minPremium),
      account_id: d.accountId,
      min_balance: minBalance,
      bundled: d.bundled,
      renewal_date: d.renewalDate === '' ? null : d.renewalDate,
      premiums: premiums.premiums,
    };
    products.push(product);
  }
  const tiers = parseTiers(terms.bundleTiers);
  if ('error' in tiers) return { error: `Bundle discount: ${tiers.error}` };
  const minPolicies = Number(terms.bundleMinPolicies.trim() || '2');
  if (!Number.isInteger(minPolicies) || minPolicies < 1) {
    return { error: 'Bundle discount: the minimum number of policies must be a whole number.' };
  }
  return {
    config: {
      terms: {
        base_rate: baseRate,
        bonus_from: terms.bonusFrom,
        total_cap: totalCap,
        income_cap: optionalCap(terms.incomeCap),
        insurance_cap: optionalCap(terms.insuranceCap),
        investment_cap: optionalCap(terms.investmentCap),
        bundle_tiers: tiers.tiers,
        bundle_min_policies: minPolicies,
      },
      products,
    },
  };
}

/** The saved configuration with a different selection (to save what was just tried). */
export function withSelection(data: MortgageBonus, kept: Set<number>): BonusConfigInput {
  const t = data.terms;
  if (t === null) throw new Error('no terms to save');
  return {
    terms: t,
    products: data.products.map((p) => ({
      name: p.name,
      group: p.group,
      points: p.points,
      annual_cost: p.annual_cost,
      cost_if_dropped: p.cost_if_dropped,
      always: p.always,
      selected: (p.always ?? false) || kept.has(p.id),
      min_premium: p.min_premium,
      account_id: p.account_id,
      min_balance: p.min_balance,
      bundled: p.bundled,
      renewal_date: p.renewal_date,
      premiums: p.premiums,
    })),
  };
}

/** Product ids marked as selected (always-kept ones included). */
export const savedSelection = (data: MortgageBonus): Set<number> =>
  new Set(data.products.filter((p) => p.always || p.selected).map((p) => p.id));

export const sameSet = (a: Set<number>, b: Set<number>): boolean =>
  a.size === b.size && [...a].every((x) => b.has(x));

/** Why a product earns nothing today, or null when it meets its condition. */
export function conditionNote(p: BonusProduct, balances: Map<number, string>): string | null {
  if (p.eligible) return null;
  if (p.min_premium !== null && p.min_premium !== undefined) {
    if (Number(p.annual_cost) <= Number(p.min_premium)) {
      return `earns nothing: the premium must be above ${formatEuro(p.min_premium)} a year`;
    }
  }
  if (p.min_balance !== null && p.min_balance !== undefined) {
    const balance = p.account_id === null ? undefined : balances.get(p.account_id ?? -1);
    const now = balance === undefined ? '' : ` (now ${formatEuro(balance)})`;
    return `earns nothing until it reaches ${formatEuro(p.min_balance)}${now}`;
  }
  return 'earns nothing today';
}

export interface Scenario {
  key: 'selection' | 'cheapest' | 'everything' | 'minimum';
  label: string;
  outcome: BonusOutcome;
}

export function scenarios(data: MortgageBonus): Scenario[] {
  const rows: Scenario[] = [];
  const add = (key: Scenario['key'], label: string, outcome: BonusOutcome | null | undefined) => {
    if (outcome) rows.push({ key, label, outcome });
  };
  add('selection', 'Your selection', data.selection);
  add('cheapest', 'Cheapest combination', data.cheapest);
  add('everything', 'Keep everything', data.everything);
  add('minimum', 'Only what is always kept', data.minimum);
  return rows;
}

/** One sentence: what changes and what it saves if you move from the selection to the cheapest. */
export function advice(data: MortgageBonus): string | null {
  const sel = data.selection;
  const best = data.cheapest;
  if (!sel || !best) return null;
  const saving = Number(sel.total_to_end) - Number(best.total_to_end);
  if (saving < 1) return 'Your selection is already the cheapest combination.';
  const name = (id: number) => data.products.find((p) => p.id === id)?.name ?? `#${id}`;
  const keep = new Set(best.kept);
  const have = new Set(sel.kept);
  const drop = sel.kept.filter((id) => !keep.has(id)).map(name);
  const add = best.kept.filter((id) => !have.has(id)).map(name);
  const parts = [
    drop.length ? `dropping ${list(drop)}` : '',
    add.length ? `adding ${list(add)}` : '',
  ].filter(Boolean);
  const year = Number(sel.first_year_total) - Number(best.first_year_total);
  return (
    `${capitalise(parts.join(' and '))} would save ${formatEuro(saving.toFixed(2))} to the end of ` +
    `the loan (${formatEuro(year.toFixed(2))} in the first year at the bonified rate).`
  );
}

const list = (names: string[]): string =>
  names.length <= 1 ? names.join('') : `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`;

const capitalise = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1);

/** "Keep it: +312 €" / "Drop it: saves 210 €" for a product's value to the end. */
export function valueLabel(value: string): string {
  const n = Number(value);
  if (Math.abs(n) < 1) return 'makes no difference';
  return n > 0
    ? `keeping it saves ${formatEuro(value)}`
    : `dropping it saves ${formatEuro(String(-n))}`;
}

/** "1.083,74 €" or "1083.74" or "1083,74" -> "1083.74"; anything else -> null. */
export function parseEuro(text: string): string | null {
  let t = text.replace(/€/g, '').replace(/\s/g, '');
  if (t === '') return null;
  if (t.includes(',')) t = t.replace(/\./g, '').replace(',', '.');
  return /^\d+(\.\d+)?$/.test(t) ? String(Number(t)) : null;
}

type Premium = { year: number; amount: string };

/** One policy year per line: the year first, the premium last (pasted table rows work). */
export function parsePremiums(text: string): { premiums: Premium[] } | { error: string } {
  const premiums: Premium[] = [];
  for (const raw of text.split('\n')) {
    const line = raw.trim();
    if (line === '') continue;
    const year = Number(line.slice(0, 4));
    const amounts = line.slice(4).match(/[\d.,]+(?:\s?€)?/g) ?? [];
    const amount = amounts.length ? parseEuro(amounts[amounts.length - 1]) : null;
    if (!Number.isInteger(year) || year < 1900 || amount === null) {
      return { error: `cannot read "${line}" (use "2027 432,95").` };
    }
    if (premiums.some((p) => p.year === year)) return { error: `${year} appears twice.` };
    premiums.push({ year, amount });
  }
  return { premiums: premiums.sort((a, b) => a.year - b.year) };
}

export const formatPremiums = (premiums: { year: number; amount: string }[]): string =>
  premiums.map((p) => `${p.year} ${p.amount}`).join('\n');

type Tier = { from_total: string; discount: string };

/** One tier per line: "from total  discount %", e.g. "500,01 3". */
export function parseTiers(text: string): { tiers: Tier[] } | { error: string } {
  const tiers: Tier[] = [];
  for (const raw of text.split('\n')) {
    const line = raw.trim();
    if (line === '') continue;
    const parts = line.replace(/%/g, '').split(/\s+/);
    const from = parts.length === 2 ? parseEuro(parts[0]) : null;
    const discount = parts.length === 2 ? percentToRatio(parts[1]) : null;
    if (from === null || discount === null) {
      return { error: `cannot read "${line}" (use "500,01 3" for 3% from 500,01).` };
    }
    tiers.push({ from_total: from, discount });
  }
  return { tiers };
}

export const formatTiers = (tiers: { from_total: string; discount: string }[]): string =>
  tiers.map((t) => `${t.from_total} ${ratioToPercent(t.discount)}`).join('\n');

/** "rises to 4.163,08 € by 2056" for a product with a premium schedule, else null. */
export function scheduleNote(p: BonusProduct, until: string | null): string | null {
  const table = p.premiums ?? [];
  if (table.length === 0) return null;
  const lastYear = until === null ? Infinity : Number(until.slice(0, 4));
  const within = table.filter((x) => x.year <= lastYear);
  const last = within.length ? within[within.length - 1] : table[table.length - 1];
  return `rises to ${formatEuro(last.amount)} a year by ${last.year}`;
}
