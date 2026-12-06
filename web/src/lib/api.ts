import type { components } from './api-schema';

/**
 * Base URL of the API. Same-origin `/api` by default: the Vite dev server and the nginx image
 * both proxy it to the API, so the browser never makes a cross-origin call. Set VITE_API_URL
 * only to point at an API on another origin.
 */
export const API_URL: string = import.meta.env.VITE_API_URL ?? '/api';

export type Health = { status: string };
export type Overview = components['schemas']['OverviewOut'];
export type AccountPosition = components['schemas']['AccountPositionOut'];
export type KindTotal = components['schemas']['KindTotalOut'];
export type ImportSummary = components['schemas']['ImportSummaryOut'];
export type FundSummary = components['schemas']['FundSummaryOut'];
export type FundPerformance = components['schemas']['FundPerformanceOut'];
export type PeriodRow = components['schemas']['PeriodRowOut'];
export type Treasury = components['schemas']['TreasuryOut'];
export type TreasuryPosition = components['schemas']['PositionOut'];
export type NetWorthPoint = components['schemas']['NetWorthPointOut'];
export type Projections = components['schemas']['ProjectionsOut'];
export type FundProjection = components['schemas']['FundProjectionOut'];
export type ProjectionScenario = components['schemas']['ScenarioOut'];
export type ProjectionPoint = components['schemas']['PointOut'];
export type ProjectionSettings = components['schemas']['ProjectionSettingsOut'];
export type PlanInput = components['schemas']['PlanIn'];
export type Loans = components['schemas']['LoansOut'];
export type Loan = components['schemas']['LoanOut'];
export type PaymentRow = components['schemas']['PaymentRowOut'];
export type LoanTermsInput = components['schemas']['LoanTermsIn'];
export interface LoanQuery {
  extraMonthly?: string;
  lumpSum?: string;
  lumpDate?: string;
  lumpLowersPayment?: boolean;
  investReturn?: string;
}
export type Planning = components['schemas']['PlanningOut'];
export type PlanResult = components['schemas']['PlanResultOut'];
export type PlanOption = components['schemas']['AccountOptionOut'];
export type PlanStepInput = components['schemas']['StepIn'];
export type PlanYield = components['schemas']['YieldRowOut'];
export type CashTermsRow = components['schemas']['CashTermsOut'];
export type CashTermsInput = components['schemas']['CashTermsIn'];
export type AllocationPlanInput = components['schemas']['AllocationPlanIn'];
export type Period = 'week' | 'month' | 'quarter' | 'year';
export type BonusLoanChoice = components['schemas']['BonusLoanChoiceOut'];
export type MortgageBonus = components['schemas']['MortgageBonusOut'];
export type BonusProduct = components['schemas']['BonusProductOut'];
export type BonusOutcome = components['schemas']['BonusOutcomeOut'];
export type BonusConfigInput = components['schemas']['BonusConfigIn'];
export type BonusProductInput = components['schemas']['BonusProductIn'];
export type BonusTermsInput = components['schemas']['BonusTermsIn'];
export type InsuranceSuggestion = components['schemas']['InsuranceSuggestionOut'];

type Fetch = typeof fetch;

async function request<T>(path: string, fetchFn: Fetch, init?: RequestInit): Promise<T> {
  const response = await fetchFn(`${API_URL}${path}`, init);
  if (!response.ok) {
    let detail = '';
    try {
      detail = ((await response.json()) as { detail?: string }).detail ?? '';
    } catch {
      /* body is not JSON */
    }
    throw new Error(detail || `API responded ${response.status}`);
  }
  return (await response.json()) as T;
}

async function send<T>(method: string, path: string, body: unknown, fetchFn: Fetch): Promise<T> {
  return request<T>(path, fetchFn, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

export const getHealth = (fetchFn: Fetch = fetch) => request<Health>('/health', fetchFn);

/** Overview as of the end of `asOf` (YYYY-MM-DD), or of all real rows when omitted. */
export function getOverview(asOf?: string, fetchFn: Fetch = fetch): Promise<Overview> {
  const query = asOf ? `?as_of=${encodeURIComponent(asOf)}` : '';
  return request<Overview>(`/overview${query}`, fetchFn);
}

/** Re-read the Bluecoins backup on the server. */
export const runImport = (fetchFn: Fetch = fetch) =>
  request<ImportSummary>('/imports', fetchFn, { method: 'POST' });

export const getFunds = (fetchFn: Fetch = fetch) => request<FundSummary[]>('/funds', fetchFn);

export const getFundPerformance = (id: number, period: Period, fetchFn: Fetch = fetch) =>
  request<FundPerformance>(`/funds/${id}/performance?period=${period}`, fetchFn);

export const getTreasury = (fetchFn: Fetch = fetch) => request<Treasury>('/treasury', fetchFn);

/** Month-end net worth; without housing the property and its mortgage are left out. */
export const getNetWorthHistory = (includeHousing: boolean, fetchFn: Fetch = fetch) =>
  request<NetWorthPoint[]>(`/overview/history?include_housing=${includeHousing}`, fetchFn);

export const getProjections = (horizonYears: number, fetchFn: Fetch = fetch) =>
  request<Projections>(`/projections?horizon_years=${horizonYears}`, fetchFn);

export const putPlan = (accountId: number, plan: PlanInput, fetchFn: Fetch = fetch) =>
  send<unknown>('PUT', `/projections/plans/${accountId}`, plan, fetchFn);

export async function deletePlan(accountId: number, fetchFn: Fetch = fetch): Promise<void> {
  const response = await fetchFn(`${API_URL}/projections/plans/${accountId}`, { method: 'DELETE' });
  if (!response.ok) throw new Error(`API responded ${response.status}`);
}

export const putProjectionSettings = (settings: ProjectionSettings, fetchFn: Fetch = fetch) =>
  send<ProjectionSettings>('PUT', '/projections/settings', settings, fetchFn);

export function getLoans(query: LoanQuery = {}, fetchFn: Fetch = fetch): Promise<Loans> {
  const params = new URLSearchParams();
  if (query.extraMonthly) params.set('extra_monthly', query.extraMonthly);
  if (query.lumpSum) params.set('lump_sum', query.lumpSum);
  if (query.lumpDate) params.set('lump_date', query.lumpDate);
  if (query.lumpLowersPayment) params.set('lump_lowers_payment', 'true');
  if (query.investReturn) params.set('invest_return', query.investReturn);
  const text = params.toString();
  return request<Loans>(`/loans${text ? `?${text}` : ''}`, fetchFn);
}

export const putLoanTerms = (accountId: number, terms: LoanTermsInput, fetchFn: Fetch = fetch) =>
  send<unknown>('PUT', `/loans/${accountId}/terms`, terms, fetchFn);

export async function deleteLoanTerms(accountId: number, fetchFn: Fetch = fetch): Promise<void> {
  const response = await fetchFn(`${API_URL}/loans/${accountId}/terms`, { method: 'DELETE' });
  if (!response.ok) throw new Error(`API responded ${response.status}`);
}

export const getPlanning = (horizonYears: number, fetchFn: Fetch = fetch) =>
  request<Planning>(`/planning?horizon_years=${horizonYears}`, fetchFn);

/** Only the fields you pass change; `activePlanId: null` follows no plan. */
export const putPlanningSettings = (
  settings: { monthlySurplus?: string; activePlanId?: number | null },
  fetchFn: Fetch = fetch,
) =>
  send<unknown>(
    'PUT',
    '/planning/settings',
    {
      ...(settings.monthlySurplus !== undefined && { monthly_surplus: settings.monthlySurplus }),
      ...(settings.activePlanId !== undefined && { active_plan_id: settings.activePlanId }),
    },
    fetchFn,
  );

export const putCashTerms = (accountId: number, terms: CashTermsInput, fetchFn: Fetch = fetch) =>
  send<unknown>('PUT', `/planning/cash-terms/${accountId}`, terms, fetchFn);

export async function deleteCashTerms(accountId: number, fetchFn: Fetch = fetch): Promise<void> {
  const response = await fetchFn(`${API_URL}/planning/cash-terms/${accountId}`, {
    method: 'DELETE',
  });
  if (!response.ok) throw new Error(`API responded ${response.status}`);
}

export const createAllocationPlan = (plan: AllocationPlanInput, fetchFn: Fetch = fetch) =>
  send<unknown>('POST', '/planning/plans', plan, fetchFn);

export const updateAllocationPlan = (
  id: number,
  plan: AllocationPlanInput,
  fetchFn: Fetch = fetch,
) => send<unknown>('PUT', `/planning/plans/${id}`, plan, fetchFn);

export async function deleteAllocationPlan(id: number, fetchFn: Fetch = fetch): Promise<void> {
  const response = await fetchFn(`${API_URL}/planning/plans/${id}`, { method: 'DELETE' });
  if (!response.ok) throw new Error(`API responded ${response.status}`);
}

export const getBonusLoans = (fetchFn: Fetch = fetch) =>
  request<BonusLoanChoice[]>('/mortgage-bonus', fetchFn);

/** The bonus report; ``selected`` tries a choice of product ids without saving it. */
export function getMortgageBonus(
  accountId: number,
  selected: number[] | null = null,
  fetchFn: Fetch = fetch,
): Promise<MortgageBonus> {
  const query = selected === null ? '' : `?selected=${selected.join(',')}`;
  return request<MortgageBonus>(`/mortgage-bonus/${accountId}${query}`, fetchFn);
}

export const putMortgageBonus = (
  accountId: number,
  config: BonusConfigInput,
  fetchFn: Fetch = fetch,
) => send<MortgageBonus>('PUT', `/mortgage-bonus/${accountId}`, config, fetchFn);

export async function deleteMortgageBonus(
  accountId: number,
  fetchFn: Fetch = fetch,
): Promise<void> {
  const response = await fetchFn(`${API_URL}/mortgage-bonus/${accountId}`, { method: 'DELETE' });
  if (!response.ok) throw new Error(`API responded ${response.status}`);
}
