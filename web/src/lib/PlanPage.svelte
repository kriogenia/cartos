<script lang="ts">
  import { getPlanning, putPlanningSettings, type Planning } from './api';
  import ChartFrame from './charts/ChartFrame.svelte';
  import LineChart from './charts/LineChart.svelte';
  import { monthYear } from './charts/scale';
  import { tableOf } from './charts/series';
  import CashTermsRowForm from './CashTermsRowForm.svelte';
  import { formatEuro, formatPercent, isNegative } from './format';
  import PlanEditor from './PlanEditor.svelte';
  import {
    advantageSeries,
    allocationRows,
    balanceSeries,
    stepLabel,
    type Baseline,
  } from './planning';
  import { parseAmount } from './projections';

  const HORIZONS = [5, 10, 15, 20, 30];

  let horizon = $state(10);
  let data = $state<Planning | null>(null);
  let error = $state('');
  let loading = $state(false);
  let surplus = $state('');
  let surplusMessage = $state('');
  let surplusFailed = $state(false);
  let detailId = $state<number | null>(null);
  let baseline = $state<Baseline>('cash');

  async function load(years: number = horizon) {
    loading = true;
    error = '';
    try {
      data = await getPlanning(years);
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      loading = false;
    }
  }

  $effect(() => {
    void load(horizon);
  });

  // Show the saved surplus; keep the message after a save.
  $effect(() => {
    if (data) surplus = String(Number(data.settings.monthly_surplus));
  });

  async function saveSurplus(event: SubmitEvent) {
    event.preventDefault();
    const amount = parseAmount(surplus);
    if (amount === null || Number(amount) < 0) {
      surplusFailed = true;
      surplusMessage = 'Enter the monthly surplus as a plain number.';
      return;
    }
    try {
      await putPlanningSettings({ monthlySurplus: amount });
      surplusFailed = false;
      surplusMessage = 'Saved.';
      await load();
    } catch (e) {
      surplusFailed = true;
      surplusMessage = e instanceof Error ? e.message : String(e);
    }
  }

  const eur = (v: number) => formatEuro(String(v));
  const signed = (v: string) => (Number(v) > 0 ? `+${formatEuro(v)}` : formatEuro(v));
  const expects = $derived(data?.plans.some((p) => Number(p.summary.inflows) > 0) ?? false);
  const sells = $derived(data?.plans.some((p) => Number(p.summary.taxes_paid) > 0) ?? false);
  const taxed = $derived(data !== null && Number(data.gains_tax_rate) > 0);
  const ranked = $derived(
    data ? [...data.plans].sort((a, b) => a.summary.rank - b.summary.rank) : [],
  );
  const regularTotal = $derived(
    data ? data.regular_payments.reduce((sum, p) => sum + Number(p.payment), 0) : 0,
  );
  const available = $derived(data ? Number(data.settings.monthly_surplus) - regularTotal : 0);
  const chart = $derived(data ? advantageSeries(data.plans, data.reference, baseline) : null);
  const detail = $derived(
    data && data.plans.length > 0
      ? (data.plans.find((p) => p.id === detailId) ?? ranked[0] ?? null)
      : null,
  );
  const cashLoans = $derived(
    detail && data ? balanceSeries(detail, data.options, 'cash-and-loans') : null,
  );
  const fundLines = $derived(detail && data ? balanceSeries(detail, data.options, 'funds') : null);
  const rows = $derived(detail ? allocationRows(detail, 12) : []);
  const cashOptions = $derived(data ? data.options.filter((o) => o.kind === 'cash') : []);
  const running = $derived(data !== null && Number(data.settings.monthly_surplus) > 0);

  const natureOf = (kind: string, certain: boolean): string =>
    kind === 'loan'
      ? 'interest you stop paying'
      : kind === 'cash'
        ? 'interest paid (can change)'
        : certain
          ? 'return'
          : 'assumed return, not guaranteed';
</script>

<section aria-labelledby="plan-title">
  <header class="bar">
    <h2 id="plan-title">Plan</h2>
    <label>
      Horizon
      <select bind:value={horizon}>
        {#each HORIZONS as h (h)}
          <option value={h}>{h} years</option>
        {/each}
      </select>
    </label>
  </header>

  {#if error}
    <p class="error" role="alert">{error}</p>
  {/if}

  {#if data}
    {#each data.warnings as w (w)}
      <p class="notice warn" role="note">{w}</p>
    {/each}

    <details class="panel" open>
      <summary>Monthly surplus</summary>
      <form onsubmit={saveSurplus}>
        <p class="panel-note">
          What is left each month after living costs, <strong>before any loan payment</strong>. The
          regular payment of every loan is taken from it first, then the rest goes down your plan's
          steps.
        </p>
        <div class="fields">
          <label>
            Surplus a month (€)
            <input inputmode="decimal" bind:value={surplus} />
          </label>
        </div>
        <div class="actions">
          <button type="submit">Save</button>
          {#if data.suggestion.amount !== null}
            <button
              type="button"
              onclick={() => (surplus = String(Number(data?.suggestion.amount)))}
            >
              Use {formatEuro(data.suggestion.amount)}
            </button>
            <span class="hint">
              median of the last {data.suggestion.months_used} full months of income minus spending, before
              loan payments; one-offs such as the car purchase can still bend it
            </span>
          {/if}
          <span class="ok" class:error={surplusFailed} role="status">{surplusMessage}</span>
        </div>
        {#if data.regular_payments.length > 0}
          <p class="panel-note">
            Regular loan payments taken first:
            {data.regular_payments.map((p) => `${p.name} ${formatEuro(p.payment)}`).join(' + ')}
            = {eur(regularTotal)}. Left to allocate each month:
            <strong class:neg={available < 0}>{eur(available)}</strong>.
          </p>
        {/if}
      </form>
    </details>

    <table>
      <caption>Where a euro works hardest today</caption>
      <thead>
        <tr>
          <th scope="col">Destination</th>
          <th scope="col">Type</th>
          <th scope="col" class="num">Rate now</th>
          <th scope="col" class="num">After tax</th>
          <th scope="col">Then</th>
          <th scope="col">What it is</th>
        </tr>
      </thead>
      <tbody>
        {#each data.yields as y (y.account_id)}
          <tr>
            <th scope="row">{y.name}</th>
            <td>{y.kind === 'loan' ? 'Loan' : y.kind === 'cash' ? 'Cash' : 'Fund'}</td>
            <td class="num">{formatPercent(y.rate)}</td>
            <td class="num">{formatPercent(y.net_rate)}</td>
            <td>
              {#if y.next_rate !== null}
                {formatPercent(y.next_rate)} from {y.next_date}
                {#if y.net_next_rate !== null && y.net_next_rate !== y.next_rate}
                  <span class="hint"> ({formatPercent(y.net_next_rate)} after tax)</span>
                {/if}
              {:else}
                <span class="hint">—</span>
              {/if}
              {#if y.cap}<span class="hint"> (first {formatEuro(y.cap)} only)</span>{/if}
            </td>
            <td>
              {natureOf(y.kind, y.certain)}
              {#if y.kind === 'fund'}
                <span class="hint">
                  {#if y.history_return !== null}
                    · it has actually returned {formatPercent(y.history_return)} a year over {y.history_months}
                    months
                  {:else}
                    · only {y.history_months} months of history, too few to annualise
                  {/if}
                  (change the assumption on the Projections page)
                </span>
              {/if}
              {#if y.bonus}
                <span class="hint">
                  + {formatEuro(y.bonus)} a month saveback if you keep investing
                </span>
              {/if}
            </td>
          </tr>
        {/each}
      </tbody>
    </table>
    <p class="notice">
      Paying off a loan is a certain return equal to its rate; a fund's return is an assumption you
      set on the Projections page. Cash interest is shown after the tax you enter for each account;
      fund returns are before tax. A monthly saveback is extra money that only a fixed investment
      earns, so it is not part of the rate.
    </p>

    <details class="panel">
      <summary>Interest on your cash accounts</summary>
      <p class="panel-note">
        Interest is credited monthly on the balance (only up to the limit, if there is one), net of
        the tax you enter. If the rate changes mid-month, the month uses the days-weighted average.
      </p>
      {#each cashOptions as option (option.id)}
        <CashTermsRowForm
          {option}
          terms={data.cash_terms.find((t) => t.account_id === option.id)}
          onchanged={() => void load()}
        />
      {/each}
    </details>

    <h3>Plans</h3>
    {#each data.plans as plan (plan.id)}
      <PlanEditor
        {plan}
        options={data.options}
        followed={plan.id === data.settings.active_plan_id}
        onchanged={() => void load()}
      />
    {/each}
    <PlanEditor plan={null} options={data.options} onchanged={() => void load()} />

    {#if data.plans.length > 0 && !running}
      <p class="notice warn" role="note">Enter your monthly surplus above to run the plans.</p>
    {/if}

    {#if data.plans.length > 0 && running && chart}
      <div class="scroll">
        <table class="wide">
          <caption>
            Plans compared after {data.horizon_years} years (net worth of the accounts in your plans,
            {taxed
              ? `ranked after ${formatPercent(data.gains_tax_rate)} tax on fund gains`
              : 'before tax on fund gains'}). Keeping everything as cash would end at
            {formatEuro(data.reference?.summary.final_wealth ?? '0')}.
          </caption>
          <thead>
            <tr>
              <th scope="col">Plan</th>
              <th scope="col" class="num">Final net worth</th>
              {#if taxed}<th scope="col" class="num">After tax on fund gains</th>{/if}
              <th scope="col" class="num">Behind the best</th>
              <th scope="col" class="num">Gain over keeping cash</th>
              <th scope="col">Loans repaid</th>
              <th scope="col">Balances reached</th>
              <th scope="col" class="num">Interest earned</th>
              <th scope="col" class="num">Saveback earned</th>
              {#if sells}<th scope="col" class="num">Tax on sales</th>{/if}
              {#if expects}<th scope="col" class="num">Expected inflows</th>{/if}
              <th scope="col" class="num">Loan interest paid</th>
            </tr>
          </thead>
          <tbody>
            {#each ranked as p (p.id)}
              <tr>
                <th scope="row" class:best={p.summary.rank === 1}>
                  {p.summary.rank}. {p.name}
                </th>
                <td class="num">{formatEuro(p.summary.final_wealth)}</td>
                {#if taxed}<td class="num">{formatEuro(p.summary.after_tax_wealth)}</td>{/if}
                <td class="num" class:neg={isNegative(p.summary.delta_vs_best)}>
                  {Number(p.summary.delta_vs_best) === 0 ? 'best' : signed(p.summary.delta_vs_best)}
                </td>
                <td class="num">{signed(p.summary.gain_vs_reference)}</td>
                <td>
                  {#each p.summary.loan_payoffs.filter((l) => l.payoff !== null || p.steps.some((s) => s.kind === 'loan' && s.account_id === l.account_id)) as l (l.account_id)}
                    <div>{l.name}: {l.payoff ? monthYear(l.payoff) : 'after the horizon'}</div>
                  {:else}
                    <span class="hint">—</span>
                  {/each}
                </td>
                <td>
                  {#each p.summary.targets as t (t.step_index)}
                    <div>
                      {t.account_name}
                      {formatEuro(t.target)}:
                      {t.reached ? monthYear(t.reached) : 'not reached'}
                    </div>
                  {:else}
                    <span class="hint">—</span>
                  {/each}
                </td>
                <td class="num">{formatEuro(p.summary.interest_earned)}</td>
                <td class="num">
                  {Number(p.summary.bonuses) === 0 ? '—' : formatEuro(p.summary.bonuses)}
                </td>
                <td class="num">{formatEuro(p.summary.loan_interest)}</td>
                {#if sells}<td class="num">{formatEuro(p.summary.taxes_paid)}</td>{/if}
                {#if expects}<td class="num">{formatEuro(p.summary.inflows)}</td>{/if}
              </tr>
            {/each}
          </tbody>
        </table>
      </div>

      <header class="bar">
        <h3>
          {baseline === 'cash'
            ? 'Advantage over keeping the money as cash'
            : 'Behind the best plan'}
        </h3>
        <label>
          Compare with
          <select bind:value={baseline}>
            <option value="cash">keeping the money as cash</option>
            <option value="best">the best plan</option>
          </select>
        </label>
      </header>
      {#if chart.series.length === 0}
        <p class="notice">Add a second plan to see how plans compare with the best one.</p>
      {:else}
        <ChartFrame
          title={baseline === 'cash'
            ? 'Net worth gained, before tax'
            : 'Net worth given up, before tax'}
          subtitle="plan minus {chart.baselineName}, after each month{chart.hidden > 0
            ? `; the ${chart.hidden} lowest-ranked plan(s) are not drawn`
            : ''}"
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
            includeZero
            ariaLabel="Each plan's net worth compared with {chart.baselineName}"
          />
        </ChartFrame>
      {/if}

      {#if detail && cashLoans && fundLines}
        <header class="bar">
          <h3>Plan in detail</h3>
          <label>
            Plan
            <select value={detail.id} onchange={(e) => (detailId = Number(e.currentTarget.value))}>
              {#each data.plans as p (p.id)}
                <option value={p.id}>{p.name}</option>
              {/each}
            </select>
          </label>
        </header>
        {#each detail.warnings as w (w)}
          <p class="notice warn" role="note">{w}</p>
        {/each}

        <div class="charts">
          {#if cashLoans.series.length > 0}
            <ChartFrame
              title="Cash and loans in “{detail.name}”"
              subtitle="loans as the amount still owed"
              legend={cashLoans.series.map((s) => ({ name: s.name, color: s.color }))}
              table={tableOf(
                cashLoans.labels,
                cashLoans.series.map((s) => ({ name: s.name, values: s.values })),
                eur,
              )}
              {loading}
            >
              <LineChart
                labels={cashLoans.labels}
                series={cashLoans.series}
                format={eur}
                ariaLabel="Cash balances and loans in {detail.name} over time"
              />
            </ChartFrame>
          {/if}
          {#if fundLines.series.length > 0}
            <ChartFrame
              title="Funds in “{detail.name}”"
              subtitle="at the returns you assumed"
              legend={fundLines.series.map((s) => ({ name: s.name, color: s.color }))}
              table={tableOf(
                fundLines.labels,
                fundLines.series.map((s) => ({ name: s.name, values: s.values })),
                eur,
              )}
              {loading}
            >
              <LineChart
                labels={fundLines.labels}
                series={fundLines.series}
                format={eur}
                ariaLabel="Fund values in {detail.name} over time"
              />
            </ChartFrame>
          {/if}
        </div>

        <div class="scroll">
          <table class="wide">
            <caption>Where the surplus goes, first 12 months</caption>
            <thead>
              <tr>
                <th scope="col">Month</th>
                {#each detail.steps as s, i (i)}
                  <th scope="col" class="num">
                    {stepLabel(s)}
                    {#if s.note}<span class="step-note-text">{s.note}</span>{/if}
                  </th>
                {/each}
                <th scope="col" class="num">Set aside</th>
                <th scope="col" class="num">Cash interest</th>
              </tr>
            </thead>
            <tbody>
              {#each rows as r (r.month)}
                <tr>
                  <th scope="row">{r.month}</th>
                  {#each r.amounts as a, i (i)}
                    <td class="num">{a === 0 ? '—' : eur(a)}</td>
                  {/each}
                  <td class="num">{r.aside === 0 ? '—' : eur(r.aside)}</td>
                  <td class="num">{r.interest === 0 ? '—' : eur(r.interest)}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      {/if}
    {/if}

    <p class="notice">
      The simulation runs month by month from today. Each month: interest is credited on cash
      accounts, funds grow at the return you assumed, loans take their regular payment, then the
      surplus goes down the steps in order. A transfer or an expected inflow moves money once, in
      its month (plans are ranked without the money that arrives from outside, so what counts is
      what each plan does with it), before the other steps (a fund sold pays tax on its gain at the
      rate set on the Projections page). Money no step takes stays as cash. Salary is assumed
      constant, cash interest is net of the tax you entered, fund gains are taxed only for the
      ranking (set the rate on the Projections page), and fund returns are assumptions: use the
      comparison to rank strategies, not as a forecast.
    </p>
  {:else if !error}
    <p>Loading…</p>
  {/if}
</section>
