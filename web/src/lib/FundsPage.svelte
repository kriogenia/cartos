<script lang="ts">
  import {
    getFundPerformance,
    getFunds,
    type FundPerformance,
    type FundSummary,
    type Period,
  } from './api';
  import BarChart from './charts/BarChart.svelte';
  import ChartFrame from './charts/ChartFrame.svelte';
  import LineChart from './charts/LineChart.svelte';
  import { percentAxis } from './charts/scale';
  import {
    ACCENT,
    CONTEXT,
    feeBars,
    growthComparison,
    returnBars,
    tableOf,
    valueVsInvested,
  } from './charts/series';
  import { formatEuro, formatPercent, isNegative } from './format';
  import { ALL_FUNDS_ID, hasFlow, newestFirst, PERIODS, returnNote, weekStartLabel } from './funds';

  let funds = $state<FundSummary[]>([]);
  let fundId = $state<number | null>(null);
  let period = $state<Period>('month');
  let performance = $state<FundPerformance | null>(null);
  let error = $state('');
  let loading = $state(false);
  let allMonthly = $state<FundPerformance[]>([]);

  async function loadFunds() {
    try {
      funds = await getFunds();
      fundId = funds[0]?.id ?? null;
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  }

  async function loadPerformance(id: number, p: Period) {
    loading = true;
    error = '';
    try {
      performance = await getFundPerformance(id, p);
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      loading = false;
    }
  }

  $effect(() => {
    void loadFunds();
  });

  $effect(() => {
    if (fundId !== null) void loadPerformance(fundId, period);
  });

  // The comparison chart needs every fund's monthly series, whatever fund is selected.
  $effect(() => {
    if (funds.length < 2) return;
    Promise.all(funds.map((f) => getFundPerformance(f.id, 'month')))
      .then((all) => (allMonthly = all))
      .catch(() => (allMonthly = []));
  });

  const summary = $derived(performance?.summary ?? null);
  const rows = $derived(performance ? newestFirst(performance.rows) : []);
  const showSaveback = $derived(performance ? hasFlow(performance.rows, 'saveback') : false);
  const showFees = $derived(performance ? hasFlow(performance.rows, 'fees') : false);
  const ascending = $derived(performance?.rows ?? []);
  const valueData = $derived(valueVsInvested(ascending));
  const returnData = $derived(returnBars(ascending));
  const feeData = $derived(feeBars(ascending));
  const growth = $derived(growthComparison(allMonthly));
  const unit = $derived(period);
  const inProgress = $derived(ascending.some((r) => r.partial));
  const eur = (v: number) => formatEuro(String(v));
  const pct = (v: number) => formatPercent(String(v));
  const index = (v: number) => v.toFixed(1);
  const signed = (v: string) => (Number(v) > 0 ? `+${formatEuro(v)}` : formatEuro(v));
</script>

<section aria-labelledby="funds-title">
  <header class="bar">
    <h2 id="funds-title">Funds</h2>
    <label>
      Fund
      <select bind:value={fundId} disabled={funds.length === 0}>
        {#if funds.length > 1}
          <option value={ALL_FUNDS_ID}>All funds (joint)</option>
        {/if}
        {#each funds as f (f.id)}
          <option value={f.id}>{f.name}</option>
        {/each}
      </select>
    </label>
    <fieldset class="segmented">
      <legend class="sr-only">Period</legend>
      {#each PERIODS as p (p.value)}
        <label>
          <input type="radio" name="period" value={p.value} bind:group={period} />
          {p.label}
        </label>
      {/each}
    </fieldset>
  </header>

  {#if error}
    <p class="error" role="alert">{error}</p>
  {/if}

  {#if summary}
    <div class="cards">
      <article class="card main">
        <h3>Value</h3>
        <p class="value">{formatEuro(summary.value)}</p>
        <p class="hint">{summary.months} months of history</p>
      </article>
      <article class="card">
        <h3>Own contributions</h3>
        <p class="value">{formatEuro(summary.contributions)}</p>
        <p class="hint">avg {formatEuro(summary.avg_monthly_contribution)} / month</p>
      </article>
      <article class="card">
        <h3>Investor gain</h3>
        <p class="value" class:neg={isNegative(summary.investor_gain)}>
          {signed(summary.investor_gain)}
        </p>
        <p class="hint">{formatPercent(summary.investor_return)} on own money</p>
      </article>
      <article class="card">
        <h3>Market gain</h3>
        <p class="value" class:neg={isNegative(summary.market_gain)}>
          {signed(summary.market_gain)}
        </p>
        <p class="hint">
          {formatPercent(summary.market_return)}
          {#if Number(summary.saveback) !== 0}(incl. {formatEuro(summary.saveback)} saveback){/if}
        </p>
      </article>
      <article class="card">
        <h3>Time-weighted return</h3>
        <p class="value" class:neg={isNegative(summary.twr)}>{formatPercent(summary.twr)}</p>
        <p class="hint">
          per year: {formatPercent(summary.annualised_twr)}
          {#if summary.annualised_twr === null}(needs 12+ months){/if}
        </p>
        <p class="hint">
          money-weighted (XIRR): {formatPercent(summary.xirr)}
          {#if summary.xirr === null}(needs 12+ months){/if}
        </p>
      </article>
      <article class="card">
        <h3>Risk</h3>
        <p class="value">{formatPercent(summary.volatility)}</p>
        <p class="hint">
          yearly volatility
          {#if summary.volatility === null}(needs 6+ months){/if}
        </p>
        <p class="hint">worst fall from a peak: {formatPercent(summary.max_drawdown)}</p>
      </article>
      <article class="card">
        <h3>Fees paid</h3>
        <p class="value">{formatEuro(summary.fees)}</p>
        <p class="hint">
          {formatPercent(summary.annual_fee_rate)} a year on average value
          {#if summary.annual_fee_rate === null}(needs 12+ months){/if}
        </p>
      </article>
    </div>

    <div class="charts">
      <ChartFrame
        title="Value and own contributions"
        subtitle="the gap between the lines is your gain"
        legend={[
          { name: 'Value', color: ACCENT },
          { name: 'Own contributions', color: CONTEXT },
        ]}
        table={tableOf(
          valueData.labels,
          valueData.series.map((x) => ({ name: x.name, values: x.values })),
          eur,
        )}
        {loading}
      >
        <LineChart
          labels={valueData.labels}
          series={valueData.series}
          format={eur}
          ariaLabel="Value and own contributions of {summary.name} per {unit}"
        />
      </ChartFrame>

      <ChartFrame
        title="Return per {unit}"
        subtitle={inProgress ? '* period still in progress' : 'time-weighted'}
        legend={[
          { name: 'Gain', color: 'var(--pos)', kind: 'bar' },
          { name: 'Loss', color: 'var(--neg)', kind: 'bar' },
        ]}
        table={tableOf(returnData.labels, [{ name: 'Return', values: returnData.values }], pct)}
        {loading}
      >
        <BarChart
          labels={returnData.labels}
          values={returnData.values}
          format={pct}
          axis={percentAxis}
          diverging
          name="Return"
          ariaLabel="Return of {summary.name} per {unit}"
        />
      </ChartFrame>

      {#if showFees}
        <ChartFrame
          title="Fees per {unit}"
          table={tableOf(feeData.labels, [{ name: 'Fees', values: feeData.values }], eur)}
          {loading}
        >
          <BarChart
            labels={feeData.labels}
            values={feeData.values}
            format={eur}
            name="Fees"
            ariaLabel="Fees charged on {summary.name} per {unit}"
          />
        </ChartFrame>
      {/if}

      {#if growth.series.length > 1}
        <ChartFrame
          title="Growth of 100 invested, per fund"
          subtitle="monthly, time-weighted: contributions do not count"
          legend={growth.series.map((x) => ({ name: x.name, color: x.color }))}
          table={tableOf(
            growth.labels,
            growth.series.map((x) => ({ name: x.name, values: x.values })),
            index,
          )}
        >
          <LineChart
            labels={growth.labels}
            series={growth.series}
            format={index}
            ariaLabel="Growth of 100 invested in each fund"
          />
        </ChartFrame>
      {/if}
    </div>

    <div class="scroll">
      <table class="wide">
        <caption>
          {PERIODS.find((p) => p.value === period)?.label} performance, newest first. {returnNote(
            period,
          )}
        </caption>
        <thead>
          <tr>
            <th scope="col">Period</th>
            <th scope="col" class="num">Contributed</th>
            {#if showSaveback}<th scope="col" class="num">Saveback</th>{/if}
            {#if showFees}<th scope="col" class="num">Fees</th>{/if}
            <th scope="col" class="num">Gain in period</th>
            <th scope="col" class="num">Return</th>
            <th scope="col" class="num">Value</th>
            <th scope="col" class="num">Invested</th>
            <th scope="col" class="num">Total gain</th>
            <th scope="col" class="num">Total return</th>
          </tr>
        </thead>
        <tbody>
          {#each rows as r (r.period_start)}
            <tr>
              <th scope="row">
                {r.label}{#if period === 'week'}<span class="hint">
                    · {weekStartLabel(r.period_start)}
                  </span>{/if}{#if r.partial}<span class="hint"> (so far)</span>{/if}
              </th>
              <td class="num">{formatEuro(r.contributions)}</td>
              {#if showSaveback}<td class="num">{formatEuro(r.saveback)}</td>{/if}
              {#if showFees}<td class="num">{formatEuro(r.fees)}</td>{/if}
              <td class="num" class:neg={isNegative(r.gain_change)}>{signed(r.gain_change)}</td>
              <td class="num" class:neg={isNegative(r.period_return)}>
                {formatPercent(r.period_return)}
              </td>
              <td class="num">{formatEuro(r.value)}</td>
              <td class="num">{formatEuro(r.invested)}</td>
              <td class="num" class:neg={isNegative(r.market_gain)}>{signed(r.market_gain)}</td>
              <td class="num" class:neg={isNegative(r.market_return)}>
                {formatPercent(r.market_return)}
              </td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {:else if loading}
    <p>Loading…</p>
  {:else if funds.length === 0 && !error}
    <p>No market-valued funds found in the backup.</p>
  {/if}
</section>
