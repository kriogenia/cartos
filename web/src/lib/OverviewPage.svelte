<script lang="ts">
  import {
    getNetWorthHistory,
    getOverview,
    getPlanning,
    runImport,
    type NetWorthPoint,
    type Overview,
    type Planning,
  } from './api';
  import ChartFrame from './charts/ChartFrame.svelte';
  import LineChart from './charts/LineChart.svelte';
  import { netWorthSeries, tableOf } from './charts/series';
  import { formatEuro } from './format';
  import { nextMonth } from './planning';
  import { monthYear } from './charts/scale';
  import { composition, groupAccounts, kindLabel } from './overview';

  let asOf = $state('');
  let data = $state<Overview | null>(null);
  let error = $state('');
  let loading = $state(false);
  let housing = $state(true);
  let history = $state<NetWorthPoint[]>([]);
  let historyLoading = $state(false);
  let planning = $state<Planning | null>(null);
  let planningError = $state(false);

  async function load(date: string) {
    loading = true;
    error = '';
    try {
      data = await getOverview(date || undefined);
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      loading = false;
    }
  }

  async function reimport() {
    loading = true;
    error = '';
    try {
      await runImport();
      data = await getOverview(asOf || undefined);
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      loading = false;
    }
  }

  $effect(() => {
    void load(asOf);
  });

  // Net worth history follows the "include property and mortgage" switch.
  $effect(() => {
    historyLoading = true;
    getNetWorthHistory(housing)
      .then((points) => (history = points))
      .catch((e: unknown) => (error = e instanceof Error ? e.message : String(e)))
      .finally(() => (historyLoading = false));
  });

  // Where next month's surplus goes comes from the plan you follow; it is independent of "As of".
  $effect(() => {
    getPlanning(1)
      .then((p) => (planning = p))
      .catch(() => (planningError = true));
  });
  const next = $derived(planning ? nextMonth(planning) : null);

  // The "As of" date scopes the chart too: show history up to that day.
  const visibleHistory = $derived(asOf ? history.filter((p) => p.date <= asOf) : history);
  const netWorth = $derived(netWorthSeries(visibleHistory));
  const eur = (v: number) => formatEuro(String(v));
  const groups = $derived(data ? groupAccounts(data.accounts) : null);
  const bars = $derived(data ? composition(data.by_kind) : []);
</script>

<section aria-labelledby="overview-title">
  <header class="bar">
    <h2 id="overview-title">Overview</h2>
    <label>
      As of
      <input type="date" bind:value={asOf} />
    </label>
    <label>
      <input type="checkbox" bind:checked={housing} />
      Include property and mortgage
    </label>
    <button type="button" onclick={reimport} disabled={loading}>Reload backup</button>
  </header>

  {#if error}
    <p class="error" role="alert">{error}</p>
  {/if}

  {#if data && groups}
    <div class="cards">
      <article class="card main">
        <h3>Net worth</h3>
        <p class="value">{formatEuro(data.net_worth)}</p>
        {#if data.adjusted_net_worth !== null && data.treasury_unaccrued_discount !== null}
          <p class="hint">
            {formatEuro(data.adjusted_net_worth)} after removing {formatEuro(
              data.treasury_unaccrued_discount,
            )} of treasury discount not earned yet
          </p>
        {/if}
      </article>
      <article class="card">
        <h3>Assets</h3>
        <p class="value">{formatEuro(data.assets_total)}</p>
      </article>
      <article class="card">
        <h3>Liabilities</h3>
        <p class="value">{formatEuro(data.liabilities_total)}</p>
      </article>
      <article class="card">
        <h3>Shared pending</h3>
        <p class="value">{formatEuro(data.shared_balance)}</p>
        <p class="hint">{Number(data.shared_balance) >= 0 ? 'owed to you' : 'you owe'}</p>
      </article>
    </div>

    {#if next}
      <section class="panel next-month" aria-labelledby="next-title">
        <h3 id="next-title">Where to put this month's surplus</h3>
        <p class="hint">
          From {next.chosen ? 'your plan' : 'the best-ranked plan (choose one on the Plan page)'}, “{next.planName}”:
          {formatEuro(next.surplus)} left after
          {formatEuro(next.regularPayments)} of regular loan payments, for {monthYear(next.date)}.
        </p>
        <table>
          <caption class="sr-only">Moves for this month</caption>
          <tbody>
            {#each next.moves as m (m.label)}
              <tr>
                <th scope="row">{m.label}</th>
                <td class="num">{formatEuro(m.amount)}</td>
              </tr>
            {:else}
              <tr><td class="hint">Nothing to move: your accounts already meet every step.</td></tr>
            {/each}
            {#if Number(next.aside) > 0}
              <tr>
                <th scope="row">Stays as cash (no step takes it)</th>
                <td class="num">{formatEuro(next.aside)}</td>
              </tr>
            {/if}
          </tbody>
        </table>
        {#if Number(next.shortfall) > 0}
          <p class="notice warn" role="note">
            The surplus does not cover the regular payments: {formatEuro(next.shortfall)} short.
          </p>
        {/if}
        <p class="hint"><a href="#/plan">Edit plans</a></p>
      </section>
    {:else if planning && !planningError && planning.plans.length === 0}
      <p class="hint">
        Add a plan on the <a href="#/plan">Plan</a> page to see here where each month's surplus should
        go.
      </p>
    {/if}

    {#if visibleHistory.length > 1}
      <ChartFrame
        title="Net worth over time"
        subtitle="month-end; steps are accounts being added to Bluecoins (e.g. the flat and its mortgage)"
        table={tableOf(
          netWorth.labels,
          netWorth.series.map((x) => ({ name: x.name, values: x.values })),
          eur,
        )}
        loading={historyLoading}
      >
        <LineChart
          labels={netWorth.labels}
          series={netWorth.series}
          format={eur}
          area
          ariaLabel="Net worth at each month-end"
        />
      </ChartFrame>
    {/if}

    <div class="columns">
      <div>
        <table>
          <caption>Assets</caption>
          <thead>
            <tr>
              <th scope="col">Account</th><th scope="col">Type</th><th scope="col" class="num">
                Balance
              </th>
            </tr>
          </thead>
          <tbody>
            {#each groups.assets as a (a.id)}
              <tr>
                <th scope="row">{a.name}</th>
                <td>{kindLabel(a.kind)}</td>
                <td class="num">{formatEuro(a.balance)}</td>
              </tr>
            {/each}
          </tbody>
          <tfoot>
            <tr>
              <th scope="row" colspan="2">Total assets</th><td class="num">
                {formatEuro(data.assets_total)}
              </td>
            </tr>
          </tfoot>
        </table>

        <table>
          <caption>Liabilities</caption>
          <thead>
            <tr>
              <th scope="col">Account</th><th scope="col">Type</th><th scope="col" class="num">
                Balance
              </th>
            </tr>
          </thead>
          <tbody>
            {#each groups.liabilities as a (a.id)}
              <tr>
                <th scope="row">{a.name}</th>
                <td>{kindLabel(a.kind)}</td>
                <td class="num">{formatEuro(a.balance)}</td>
              </tr>
            {/each}
          </tbody>
          <tfoot>
            <tr>
              <th scope="row" colspan="2">Total liabilities</th><td class="num">
                {formatEuro(data.liabilities_total)}
              </td>
            </tr>
          </tfoot>
        </table>
      </div>

      <figure>
        <figcaption>Composition by type</figcaption>
        <ul class="bars">
          {#each bars as b (b.kind)}
            <li>
              <span class="label">{kindLabel(b.kind)}</span>
              <span class="track">
                <span class="fill" class:negative={b.negative} style:width="{b.width}%"></span>
              </span>
              <span class="num">{formatEuro(b.total)}</span>
            </li>
          {/each}
        </ul>
      </figure>
    </div>
  {:else if loading}
    <p>Loading…</p>
  {/if}
</section>
