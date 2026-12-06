import type { Loan, PaymentRow, PlanResult } from './api';
import { monthYear, shortMonth } from './charts/scale';
import { CONTEXT, ACCENT, type Series } from './charts/series';

export const SOURCE_LABELS: Record<string, string> = {
  bluecoins: 'inferred from the interest recorded in Bluecoins',
  plan: 'entered by you',
  schedule: 'from the first scheduled payment',
  history: 'from your last payment',
  estimate: 'estimated from the rate and the maturity date',
};

export const sourceLabel = (source: string | null): string =>
  source === null ? 'unknown' : (SOURCE_LABELS[source] ?? source);

export interface YearSummary {
  year: number;
  payments: number;
  interest: number;
  principal: number;
  endBalance: number;
}

/** Roll monthly rows into calendar years (principal includes extra payments). */
export function yearlySummary(rows: PaymentRow[]): YearSummary[] {
  const years = new Map<number, YearSummary>();
  for (const r of rows) {
    const year = Number(r.date.slice(0, 4));
    const entry = years.get(year) ?? {
      year,
      payments: 0,
      interest: 0,
      principal: 0,
      endBalance: 0,
    };
    entry.payments += 1;
    entry.interest += Number(r.interest);
    entry.principal += Number(r.principal) + Number(r.extra);
    entry.endBalance = Number(r.balance);
    years.set(year, entry);
  }
  return [...years.values()];
}

/** The best plan, when it pays this loan extra. Returns null otherwise. */
export function planForLoan(
  plan: PlanResult | null | undefined,
  loanId: number,
): PlanResult | null {
  if (!plan || plan.months.length === 0) return null;
  return plan.steps.some((s) => s.kind === 'loan' && s.account_id === loanId) ? plan : null;
}

/** Calendar-year rows of one loan inside a plan: its interest, and principal incl. extras. */
export function planYearly(plan: PlanResult, loanId: number, outstanding: string): YearSummary[] {
  const years = new Map<number, YearSummary>();
  let previous = Number(outstanding);
  for (const m of plan.months) {
    const balance = Number(m.balances[loanId] ?? 0);
    const interest = m.loan_interests[loanId];
    const principal = previous - balance;
    previous = balance;
    if (interest === undefined && principal <= 0) continue;
    const year = Number(m.date.slice(0, 4));
    const entry = years.get(year) ?? {
      year,
      payments: 0,
      interest: 0,
      principal: 0,
      endBalance: 0,
    };
    entry.payments += 1;
    entry.interest += Number(interest ?? 0);
    entry.principal += principal;
    entry.endBalance = balance;
    years.set(year, entry);
  }
  return [...years.values()];
}

const monthKey = (iso: string): string => iso.slice(0, 7);

/**
 * Remaining balance from the day the loan was opened: what really happened, then the plan as it
 * stands (grey context), a what-if, and the best allocation plan when it pays this loan extra.
 * Every projection starts from today's outstanding amount; once repaid it reads 0.
 */
export function balanceSeries(
  loan: Loan,
  plan: PlanResult | null = null,
): { labels: string[]; series: Series[] } {
  const history = loan.history ?? [];
  const base = loan.baseline?.rows ?? [];
  const start = Number(loan.outstanding);
  const past = history.length > 0 ? history : null;
  const labels = [
    ...(past ? past.map((p) => shortMonth(p.date)) : ['today']),
    ...base.map((r) => shortMonth(r.date)),
  ];
  const lead = labels.length - base.length;
  const nulls = (n: number): null[] => Array<null>(n).fill(null);
  /** A projection: unknown before today, today's balance, then one value per future month. */
  const projected = (future: number[]): (number | null)[] => [...nulls(lead - 1), start, ...future];

  const series: Series[] = [];
  if (past) {
    series.push({
      id: 'actual',
      name: 'Actual',
      color: ACCENT,
      values: [...past.map((p) => Number(p.balance)), ...nulls(base.length)],
    });
  }
  series.push({
    id: 'planned',
    name: 'As planned',
    color: past || loan.what_if || plan ? CONTEXT : ACCENT,
    values: projected(base.map((r) => Number(r.balance))),
  });
  if (loan.what_if) {
    const scenario = loan.what_if.scenario.rows;
    series.push({
      id: 'what-if',
      name: 'With your extra payments',
      color: 'var(--series-2)',
      values: projected(
        base.map((_, i) => (i < scenario.length ? Number(scenario[i].balance) : 0)),
      ),
    });
  }
  if (plan) {
    const byMonth = new Map(plan.months.map((m) => [monthKey(m.date), m]));
    series.push({
      id: 'best-plan',
      name: `Best plan: ${plan.name}`,
      color: 'var(--series-3)',
      values: projected(
        base.map((r) => Number(byMonth.get(monthKey(r.date))?.balances[loan.id] ?? 0)),
      ),
    });
  }
  return { labels, series };
}

export interface ProgressSegment {
  key: 'principal-paid' | 'interest-paid' | 'principal-left' | 'interest-left';
  label: string;
  amount: number;
  /** Share of the whole cost of the loan (0-100). */
  share: number;
}

/**
 * How much of the loan has been paid and how much is left, each split into principal and
 * interest. The whole is what was borrowed plus all the interest, paid and still to come; the
 * interest still to come is known only when the loan has a payment that repays it.
 */
export function progress(loan: Loan): { segments: ProgressSegment[]; paid: number; total: number } {
  const interestLeft = loan.baseline?.repaid ? Number(loan.baseline.total_interest) : 0;
  const amounts: Omit<ProgressSegment, 'share'>[] = [
    { key: 'principal-paid', label: 'Principal paid', amount: Number(loan.principal_paid) },
    { key: 'interest-paid', label: 'Interest paid', amount: Number(loan.interest_paid) },
    { key: 'principal-left', label: 'Principal left', amount: Number(loan.outstanding) },
    { key: 'interest-left', label: 'Interest still to pay', amount: interestLeft },
  ];
  const total = amounts.reduce((sum, a) => sum + a.amount, 0);
  return {
    segments: amounts.map((a) => ({ ...a, share: total > 0 ? (a.amount / total) * 100 : 0 })),
    paid: Number(loan.principal_paid) + Number(loan.interest_paid),
    total,
  };
}

/** `2056-08-01` -> `ago 2056`; null -> a dash. */
export const dateLabel = (iso: string | null): string => (iso === null ? '—' : monthYear(iso));

/** `356` -> `29 years 8 months`. */
export function termLabel(months: number): string {
  const years = Math.floor(months / 12);
  const rest = months % 12;
  const y = years > 0 ? `${years} year${years > 1 ? 's' : ''}` : '';
  const m = rest > 0 ? `${rest} month${rest > 1 ? 's' : ''}` : '';
  return [y, m].filter(Boolean).join(' ') || '0 months';
}
