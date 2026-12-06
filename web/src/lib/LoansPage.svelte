<script lang="ts">
  import {
    getLoans,
    getPlanning,
    type Loan,
    type LoanQuery,
    type Loans,
    type PlanResult,
  } from './api';
  import ChartFrame from './charts/ChartFrame.svelte';
  import LineChart from './charts/LineChart.svelte';
  import { tableOf } from './charts/series';
  import { formatEuro, formatPercent, isNegative } from './format';
  import { activePlan } from './planning';
  import LoanProgress from './LoanProgress.svelte';
  import LoanTermsForm from './LoanTermsForm.svelte';
  import {
    balanceSeries,
    dateLabel,
    planForLoan,
    planYearly,
    sourceLabel,
    termLabel,
    yearlySummary,
  } from './loans';
  import { parseAmount, percentToRatio, ratioToPercent } from './projections';

  let extra = $state('');
  let lump = $state('');
  let lumpDate = $state('');
  let lowersPayment = $state(false);
  let investPct = $state('');
  let data = $state<Loans | null>(null);
  let error = $state('');
  let loading = $state(false);
  let bestPlan = $state<PlanResult | null>(null);

  const query = $derived<LoanQuery>({
    extraMonthly: parseAmount(extra) ?? undefined,
    lumpSum: parseAmount(lump) ?? undefined,
    lumpDate: lumpDate || undefined,
    lumpLowersPayment: lowersPayment,
    investReturn: percentToRatio(investPct) ?? undefined,
  });

  async function load(q: LoanQuery = query) {
    loading = true;
    error = '';
    try {
      data = await getLoans(q);
      // The best allocation plan is optional: without a surplus or plans there is none.
      bestPlan = await getPlanning(40)
        .then((p) => activePlan(p))
        .catch(() => null);
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      loading = false;
    }
  }

  // Reload shortly after the what-if inputs stop changing.
  $effect(() => {
    const q = query;
    const timer = setTimeout(() => void load(q), 300);
    return () => clearTimeout(timer);
  });

  const eur = (v: number) => formatEuro(String(v));
  const signed = (v: string) => (Number(v) > 0 ? `+${formatEuro(v)}` : formatEuro(v));
  const asking = $derived(Boolean(query.extraMonthly || query.lumpSum));
</script>

{#snippet loanSection(loan: Loan, defaultReturn: string)}
  {@const base = loan.baseline}
  {@const plan = planForLoan(bestPlan, loan.id)}
  {@const chart = balanceSeries(loan, plan)}
  {@const years = base ? yearlySummary(base.rows) : []}
  {@const planYears = plan ? planYearly(plan, loan.id, loan.outstanding) : []}
  <section class="loan" aria-labelledby="loan-{loan.id}">
    <h3 id="loan-{loan.id}">{loan.name}</h3>

    {#each loan.warnings as w (w)}
      <p class="notice warn" role="note">{w}</p>
    {/each}

    <div class="cards">
      <article class="card main">
        <h3>Outstanding</h3>
        <p class="value">{formatEuro(loan.outstanding)}</p>
        {#if base?.repaid}
          <p class="hint">
            repaid in {dateLabel(base.payoff_date)} ({termLabel(base.months)} left)
          </p>
        {/if}
      </article>
      <article class="card">
        <h3>Annual rate</h3>
        <p class="value">{loan.rate === null ? '—' : formatPercent(loan.rate)}</p>
        <p class="hint">{sourceLabel(loan.rate_source)}</p>
      </article>
      <article class="card">
        <h3>Monthly payment</h3>
        <p class="value">{loan.payment === null ? '—' : formatEuro(loan.payment)}</p>
        <p class="hint">{sourceLabel(loan.payment_source)}</p>
      </article>
      {#if base?.repaid}
        <article class="card">
          <h3>Interest still to pay</h3>
          <p class="value">{formatEuro(base.total_interest)}</p>
          <p class="hint">{formatEuro(base.total_paid)} in total to be paid</p>
        </article>
      {/if}
    </div>

    {#if loan.what_if}
      {@const w = loan.what_if}
      <div class="cards">
        <article class="card main">
          <h3>With your change, repaid in</h3>
          <p class="value">{dateLabel(w.scenario.payoff_date)}</p>
          <p class="hint">
            {termLabel(w.scenario.months)} instead of {termLabel(base?.months ?? 0)}
          </p>
        </article>
        <article class="card">
          <h3>Time saved</h3>
          <p class="value">{termLabel(w.months_saved)}</p>
        </article>
        <article class="card">
          <h3>Interest saved</h3>
          <p class="value">{formatEuro(w.interest_saved)}</p>
        </article>
        {#if w.payment_after}
          <article class="card">
            <h3>New monthly payment</h3>
            <p class="value">{formatEuro(w.payment_after)}</p>
            <p class="hint">instead of {formatEuro(loan.payment ?? '0')}</p>
          </article>
        {/if}
      </div>
    {:else if asking && base && !base.repaid}
      <p class="notice">The payment does not repay this loan, so there is nothing to compare.</p>
    {/if}

    {#if loan.prepay}
      {@const p = loan.prepay}
      {@const investing = Number(p.advantage_of_investing) > 0}
      <p class="notice" role="note">
        <strong>Prepay or invest?</strong> Spending {formatEuro(p.budget)} a month either way, until the
        loan would have ended ({termLabel(p.months)}): paying extra leaves you with
        {formatEuro(p.prepay_pot)} invested, investing the extra leaves
        {formatEuro(p.invest_pot)}. At {formatPercent(query.investReturn ?? defaultReturn)} a year net,
        {investing ? 'investing' : 'prepaying'} ends
        {formatEuro(String(Math.abs(Number(p.advantage_of_investing))))} ahead, before taxes. The loan's
        saving is certain; a market return is not.
      </p>
    {/if}

    <LoanProgress {loan} />

    {#if base || loan.history.length > 0}
      <ChartFrame
        title="Outstanding balance"
        subtitle="since the loan was opened, then as planned{loan.what_if
          ? ', with your extra payments'
          : ''}{plan ? ' and with your best plan' : ''}"
        legend={chart.series.map((s) => ({ name: s.name, color: s.color }))}
        table={tableOf(
          chart.labels,
          chart.series.map((s) => ({ name: s.name, values: s.values })),
          eur,
        )}
        {loading}
      >
        <LineChart
          labels={chart.labels}
          series={chart.series}
          format={eur}
          area={false}
          ariaLabel="Outstanding balance of {loan.name} over time"
        />
      </ChartFrame>
    {/if}

    {#if base}
      {#snippet yearTable(rows: typeof years, caption: string)}
        <div class="scroll">
          <table>
            <caption class="sr-only">{caption}</caption>
            <thead>
              <tr>
                <th scope="col">Year</th>
                <th scope="col" class="num">Payments</th>
                <th scope="col" class="num">Interest</th>
                <th scope="col" class="num">Principal</th>
                <th scope="col" class="num">Outstanding at year end</th>
              </tr>
            </thead>
            <tbody>
              {#each rows as y (y.year)}
                <tr>
                  <th scope="row">{y.year}</th>
                  <td class="num">{y.payments}</td>
                  <td class="num">{eur(y.interest)}</td>
                  <td class="num">{eur(y.principal)}</td>
                  <td class="num">{eur(y.endBalance)}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      {/snippet}
      <details class="fold">
        <summary>Year by year, as planned</summary>
        {@render yearTable(years, 'Year by year, as planned')}
      </details>
      {#if plan}
        <details class="fold">
          <summary>Year by year, with the best plan ({plan.name})</summary>
          {@render yearTable(planYears, `Year by year, with the best plan: ${plan.name}`)}
        </details>
      {/if}
    {/if}

    {#if loan.break_even}
      {@const b = loan.break_even}
      <article class="card wide">
        <h3>Are the bonus products worth keeping?</h3>
        <p class="value small">
          {b.first_unprofitable
            ? `They stop paying for themselves in ${dateLabel(b.first_unprofitable)}`
            : 'They pay for themselves for the whole loan'}
        </p>
        <p class="hint">
          The bonus saves {formatEuro(b.saving_now)} a month in interest today against
          {formatEuro(b.monthly_cost)} a month for the products; until then you come out
          <span class:neg={isNegative(b.total_net_until)}>{signed(b.total_net_until)}</span> ahead. The
          saving shrinks as the balance falls. This counts only the interest bonus: what the cover itself
          is worth to you (life, home, health) is not priced here.
        </p>
      </article>
    {/if}

    <LoanTermsForm {loan} onchanged={() => void load()} />
  </section>
{/snippet}

<section aria-labelledby="loans-title">
  <header class="bar">
    <h2 id="loans-title">Loans</h2>
  </header>

  <div class="fields filters">
    <label>
      Extra payment each month (€)
      <input inputmode="decimal" bind:value={extra} placeholder="0" />
    </label>
    <label>
      One-off extra payment (€)
      <input inputmode="decimal" bind:value={lump} placeholder="0" />
    </label>
    <label>
      Month of the one-off payment
      <input type="date" bind:value={lumpDate} />
    </label>
    <label>
      A one-off payment…
      <select
        value={lowersPayment ? 'payment' : 'term'}
        onchange={(e) => (lowersPayment = e.currentTarget.value === 'payment')}
      >
        <option value="term">shortens the loan</option>
        <option value="payment">lowers the payment</option>
      </select>
    </label>
    <label>
      Compare with investing at (% net a year)
      <input
        inputmode="decimal"
        bind:value={investPct}
        placeholder={data ? ratioToPercent(data.default_invest_return) : ''}
      />
    </label>
  </div>

  {#if error}
    <p class="error" role="alert">{error}</p>
  {/if}

  {#if data}
    {#if data.loans.length === 0}
      <p>No mortgage or loan accounts found in the backup.</p>
    {/if}
    {#each data.loans as loan (loan.id)}
      {@render loanSection(loan, data.default_invest_return)}
    {/each}
    <p class="notice">
      Interest each month is the balance times the annual rate divided by 12, rounded to cents, so
      the split between interest and principal changes every month. Results assume the payment stays
      the same and the rate does not change (a variable rate would need new terms).
    </p>
  {:else if !error}
    <p>Loading…</p>
  {/if}
</section>
