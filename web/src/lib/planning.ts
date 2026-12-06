import type { Planning, PlanOption, PlanResult, PlanStepInput } from './api';
import { monthYear, shortMonth } from './charts/scale';
import { CATEGORICAL, type Series } from './charts/series';
import { formatEuro } from './format';

export type StepKind = PlanStepInput['kind'];

export interface StepKindInfo {
  value: StepKind;
  label: string;
  /** Label of the amount field, or null when the step takes no amount. */
  amountLabel: string | null;
  help: string;
}

export const STEP_KINDS: StepKindInfo[] = [
  {
    value: 'fixed',
    label: 'Put a fixed amount each month',
    amountLabel: 'Amount a month (€)',
    help: 'Takes this much of the surplus every month.',
  },
  {
    value: 'min_balance',
    label: 'Keep at least this balance',
    amountLabel: 'Minimum balance (€)',
    help: 'Tops the account up to this balance, then stops until it falls below it again.',
  },
  {
    value: 'loan',
    label: 'Extra payments to a loan',
    amountLabel: null,
    help: 'Everything that is left goes to the loan until it is repaid.',
  },
  {
    value: 'rest',
    label: 'Everything that is left',
    amountLabel: null,
    help: 'Takes whatever the steps above left. Steps below it get nothing.',
  },
  {
    value: 'inflow',
    label: 'Money I expect to receive (once)',
    amountLabel: 'Amount (€)',
    help: 'Extra money arriving from outside on a date (a bonus, a refund) and where to put it. It is not part of the monthly surplus.',
  },
  {
    value: 'transfer',
    label: 'Move money from one account to another (once)',
    amountLabel: 'Amount to move (€, empty = everything)',
    help: 'Sells or withdraws from an account once and sends it to another account or a loan. Selling a fund pays tax on its gain.',
  },
];

/** A transfer's amount may be left empty: it then moves everything the source holds. */
export const amountOptional = (kind: StepKind): boolean => kind === 'transfer';

export const kindInfo = (kind: StepKind): StepKindInfo =>
  STEP_KINDS.find((k) => k.value === kind) ?? STEP_KINDS[0];

/** The accounts a step of this kind can point at (only usable ones). */
export function allowedOptions(kind: StepKind, options: PlanOption[]): PlanOption[] {
  const kinds: Record<StepKind, string[]> = {
    fixed: ['cash', 'fund', 'loan'],
    min_balance: ['cash', 'fund'],
    loan: ['loan'],
    rest: ['cash', 'fund'],
    transfer: ['cash', 'fund', 'loan'],
    inflow: ['cash', 'fund', 'loan'],
  };
  return options.filter((o) => o.usable && kinds[kind].includes(o.kind));
}

/** A step being edited: the amount is text until it is saved. */
export interface StepDraft {
  kind: StepKind;
  accountId: number | null;
  /** ``transfer`` only: the account the money is taken from. */
  sourceId: number | null;
  /** ``transfer``: the month it happens (empty = now). ``inflow``: when the money arrives. */
  start: string;
  /** ``transfer``/``inflow``: where what a loan cannot take goes. */
  backupId: number | null;
  amount: string;
  /** Extra money a fixed step earns each month it is fully funded (e.g. a saveback). */
  bonus: string;
  /** Your own words about the step; not used by the simulation. */
  note: string;
}

export const MAX_NOTE_LENGTH = 200;

export const toDraft = (step: {
  kind: string;
  account_id: number;
  amount: string | null;
  bonus?: string | null;
  source_id?: number | null;
  start?: string | null;
  backup_id?: number | null;
  note?: string | null;
}) =>
  ({
    kind: step.kind as StepKind,
    accountId: step.account_id,
    sourceId: step.source_id ?? null,
    start: step.start ?? '',
    backupId: step.backup_id ?? null,
    amount: step.amount ?? '',
    bonus: step.bonus ?? '',
    note: step.note ?? '',
  }) satisfies StepDraft;

/** Only a fixed monthly amount into cash or a fund can earn a bonus. */
export const canHaveBonus = (kind: StepKind, option: PlanOption | undefined): boolean =>
  kind === 'fixed' && (option?.kind === 'cash' || option?.kind === 'fund');

/** Turn drafts into what the API takes, or explain what is missing. */
export function toInputs(
  drafts: StepDraft[],
  options: PlanOption[] = [],
): { steps: PlanStepInput[] } | { error: string } {
  const steps: PlanStepInput[] = [];
  for (const [i, d] of drafts.entries()) {
    if (d.accountId === null) return { error: `Step ${i + 1}: choose an account.` };
    const info = kindInfo(d.kind);
    const option = options.find((o) => o.id === d.accountId);
    if (d.kind === 'transfer' && d.sourceId === null) {
      return { error: `Step ${i + 1}: choose the account to take the money from.` };
    }
    if (d.kind === 'inflow' && d.start === '') {
      return { error: `Step ${i + 1}: enter the date the money arrives.` };
    }
    let amount: string | null = null;
    if (info.amountLabel !== null) {
      const text = d.amount.trim().replace(',', '.');
      if (text === '' && amountOptional(d.kind)) {
        amount = null;
      } else if (text === '' || !Number.isFinite(Number(text)) || Number(text) < 0) {
        return { error: `Step ${i + 1}: enter ${info.amountLabel.toLowerCase()}.` };
      } else {
        amount = text;
      }
    }
    const step: PlanStepInput = { kind: d.kind, account_id: d.accountId, amount };
    if (d.kind === 'transfer' || d.kind === 'inflow') {
      if (d.kind === 'transfer') step.source_id = d.sourceId;
      if (d.start !== '') step.start = d.start;
      if (d.backupId !== null && (options.length === 0 || option?.kind === 'loan')) {
        step.backup_id = d.backupId;
      }
    }
    const bonusText = d.bonus.trim().replace(',', '.');
    if (bonusText !== '' && (options.length === 0 || canHaveBonus(d.kind, option))) {
      if (!Number.isFinite(Number(bonusText)) || Number(bonusText) < 0) {
        return { error: `Step ${i + 1}: the monthly bonus must be a number, 0 or more.` };
      }
      step.bonus = bonusText;
    }
    const note = d.note.trim();
    if (note.length > MAX_NOTE_LENGTH) {
      return { error: `Step ${i + 1}: keep the note under ${MAX_NOTE_LENGTH} characters.` };
    }
    if (note !== '') step.note = note;
    steps.push(step);
  }
  return { steps };
}

/** A copy of the list with one item moved up (-1) or down (+1). */
export function moveStep<T>(items: T[], index: number, delta: -1 | 1): T[] {
  const target = index + delta;
  if (target < 0 || target >= items.length) return items;
  const copy = [...items];
  [copy[index], copy[target]] = [copy[target], copy[index]];
  return copy;
}

/** A readable one-line description of a step. */
export function stepLabel(step: PlanResult['steps'][number]): string {
  const amount = step.amount === null ? '' : formatEuro(step.amount);
  switch (step.kind) {
    case 'fixed':
      return step.bonus
        ? `${step.account_name}: ${amount} a month (+${formatEuro(step.bonus)} bonus)`
        : `${step.account_name}: ${amount} a month`;
    case 'min_balance':
      return `${step.account_name} up to ${amount}`;
    case 'loan':
      return `Extra payments to ${step.account_name}`;
    case 'inflow':
      return `${amount} arriving${step.start ? ` ${monthYear(step.start)}` : ''} into ${step.account_name}`;
    case 'transfer':
      return `${step.amount === null ? 'All of' : amount + ' from'} ${step.source_name} to ${step.account_name}`;
    default:
      return `The rest to ${step.account_name}`;
  }
}

/** Plans keep their colour by position, so a plan never changes colour when ranks change. */
export const planColor = (index: number): string => CATEGORICAL6[index % CATEGORICAL6.length];
export const CATEGORICAL6 = [
  ...CATEGORICAL,
  'var(--series-4)',
  'var(--series-5)',
  'var(--series-6)',
];

const MAX_PLAN_LINES = 6;

export type Baseline = 'cash' | 'best';

/**
 * Net worth after each month without the money that arrived from outside (inflow steps), so a
 * plan is judged on what it does with that money and not on having it.
 */
export function ownWealth(plan: PlanResult): number[] {
  let arrived = 0;
  return plan.months.map((m) => {
    arrived += Number(m.inflows ?? 0);
    return Number(m.wealth) - arrived;
  });
}

/**
 * Each plan's net worth (without money arriving from outside) minus a baseline, month by month: keeping the money as cash, or the best
 * plan. Net worth itself is dominated by the mortgage, which is the same in every plan, so only
 * the difference shows what a plan changes.
 */
export function advantageSeries(
  plans: PlanResult[],
  reference: PlanResult | null,
  baseline: Baseline,
): { labels: string[]; series: Series[]; hidden: number; baselineName: string } {
  const base = baseline === 'cash' ? reference : (plans.find((p) => p.summary.rank === 1) ?? null);
  if (!base) return { labels: [], series: [], hidden: 0, baselineName: '' };
  const candidates = plans
    .map((plan, index) => ({ plan, index }))
    .filter(({ plan }) => baseline === 'cash' || plan.id !== base.id);
  const shown = candidates.slice(0, MAX_PLAN_LINES);
  return {
    labels: base.months.map((m) => shortMonth(m.date)),
    series: shown.map(({ plan, index }) => ({
      id: String(plan.id ?? plan.name),
      name: plan.name,
      color: planColor(index),
      values: ownWealth(plan).map((w, i) => w - ownWealth(base)[i]),
    })),
    hidden: Math.max(0, candidates.length - MAX_PLAN_LINES),
    baselineName: base.name,
  };
}

export type BalanceGroup = 'cash-and-loans' | 'funds';

/**
 * Balances of the accounts a plan touches, in two groups so that a large fund does not flatten
 * the buffers. A loan is shown only if the plan pays it extra (regular loans such as a mortgage
 * would dwarf everything and are the same in every plan). Colours are unique within a chart.
 */
export function balanceSeries(
  plan: PlanResult,
  options: PlanOption[],
  group: BalanceGroup,
): { labels: string[]; series: Series[] } {
  const labels = plan.months.map((m) => shortMonth(m.date));
  const targetedLoans = new Set(
    plan.steps.filter((s) => s.kind === 'loan').map((s) => s.account_id),
  );
  const present = new Set(Object.keys(plan.months[0]?.balances ?? {}).map(Number));
  const chosen = [...options]
    .sort((a, b) => a.id - b.id)
    .filter((o) => present.has(o.id))
    .filter((o) => (group === 'funds' ? o.kind === 'fund' : o.kind !== 'fund'))
    .filter((o) => o.kind !== 'loan' || targetedLoans.has(o.id));
  return {
    labels,
    series: chosen.map((option, i) => ({
      id: String(option.id),
      name: option.kind === 'loan' ? `${option.name} (owed)` : option.name,
      color: CATEGORICAL6[i % CATEGORICAL6.length],
      values: plan.months.map((m) => Number(m.balances[option.id] ?? 0)),
    })),
  };
}

export interface AllocationRow {
  month: string;
  amounts: number[];
  aside: number;
  interest: number;
}

/** The first months of a plan: how much each step took, and the interest around it. */
export function allocationRows(plan: PlanResult, count = 12): AllocationRow[] {
  return plan.months.slice(0, count).map((m) => ({
    month: shortMonth(m.date),
    amounts: m.allocations.map(Number),
    aside: Number(m.unallocated),
    interest: Number(m.interest_earned),
  }));
}

export interface NextMove {
  label: string;
  amount: string;
}

export interface NextMonth {
  /** True when you chose this plan, false when it is only the best-ranked. */
  chosen: boolean;
  planName: string;
  /** Month-end the first simulated month closes on. */
  date: string;
  surplus: string;
  regularPayments: string;
  moves: NextMove[];
  /** Surplus no step took: it stays where it is. */
  aside: string;
  shortfall: string;
}

/**
 * The plan you follow: the one you chose, or the best-ranked when you chose none (or deleted
 * it). Null when there are no plans.
 */
export function activePlan(data: Planning): PlanResult | null {
  const chosen = data.settings.active_plan_id ?? null;
  return (
    data.plans.find((p) => chosen !== null && p.id === chosen) ??
    data.plans.find((p) => p.summary.rank === 1) ??
    null
  );
}

const moveLabel = (step: PlanResult['steps'][number]): string => {
  switch (step.kind) {
    case 'loan':
      return `Extra payment to ${step.account_name}`;
    case 'transfer':
      return `Move from ${step.source_name} to ${step.account_name}`;
    case 'inflow':
      return `Expected money into ${step.account_name}`;
    default:
      return `Put into ${step.account_name}`;
  }
};

/**
 * What the plan you follow does with the surplus this coming month, or null when there is
 * nothing to show (no surplus entered, or no plan that can run).
 */
export function nextMonth(data: Planning): NextMonth | null {
  if (Number(data.settings.monthly_surplus) <= 0) return null;
  const best = activePlan(data);
  const first = best?.months[0];
  if (!best || !first) return null;
  const moves = best.steps
    .map((step, i) => ({ label: moveLabel(step), amount: first.allocations[i] ?? '0' }))
    .filter((m) => Number(m.amount) > 0);
  return {
    chosen: best.id !== null && best.id === (data.settings.active_plan_id ?? null),
    planName: best.name,
    date: first.date,
    surplus: data.settings.monthly_surplus,
    regularPayments: first.regular_payments,
    moves,
    aside: first.unallocated,
    shortfall: first.shortfall,
  };
}
