import type { AccountPosition, KindTotal } from './api';

export const KIND_LABELS: Record<string, string> = {
  bank: 'Bank',
  cash: 'Cash',
  investment: 'Investments',
  property: 'Property',
  mortgage: 'Mortgage',
  loan: 'Loans',
  credit_card: 'Credit cards',
  virtual: 'Shared (Splitwise)',
  crypto: 'Crypto',
  receivable: 'Receivables',
  payable: 'Payables',
  other: 'Other',
};

export const kindLabel = (kind: string): string => KIND_LABELS[kind] ?? kind;

export interface AccountGroups {
  assets: AccountPosition[];
  liabilities: AccountPosition[];
}

/** Split accounts by accounting group, keeping the server's order. */
export function groupAccounts(accounts: AccountPosition[]): AccountGroups {
  return {
    assets: accounts.filter((a) => a.group === 'asset'),
    liabilities: accounts.filter((a) => a.group === 'liability'),
  };
}

export interface Bar {
  kind: string;
  total: string;
  /** Width as a percentage of the largest absolute total, 0..100. */
  width: number;
  negative: boolean;
}

export function composition(byKind: KindTotal[]): Bar[] {
  const max = Math.max(0, ...byKind.map((k) => Math.abs(Number(k.total))));
  return byKind.map((k) => ({
    kind: k.kind,
    total: k.total,
    width: max === 0 ? 0 : (Math.abs(Number(k.total)) / max) * 100,
    negative: Number(k.total) < 0,
  }));
}
