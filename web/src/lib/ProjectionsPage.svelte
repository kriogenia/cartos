<script lang="ts">
  import { getProjections, type Projections } from './api';
  import ChartFrame from './charts/ChartFrame.svelte';
  import LineChart from './charts/LineChart.svelte';
  import { tableOf } from './charts/series';
  import { formatEuro, isNegative } from './format';
  import PlanForm from './PlanForm.svelte';
  import ProjectionSettingsForm from './ProjectionSettingsForm.svelte';
  import {
    bandSeries,
    emptyMonthsAhead,
    investedValues,
    monthsLabel,
    SCENARIO_LABELS,
    scenarioSeries,
    valueKey,
  } from './projections';

  const HORIZONS = [5, 10, 15, 20, 30, 40];

  let horizon = $state(10);
  let real = $state(false);
  let afterTax = $state(false);
  let fundKey = $state<number | 'all' | null>(null);
  let data = $state<Projections | null>(null);
  let error = $state('');
  let loading = $state(false);

  async function load(years: number = horizon) {
    loading = true;
    error = '';
    try {
      data = await getProjections(years);
      if (fundKey === null || (fundKey !== 'all' && !data.funds.some((f) => f.id === fundKey))) {
        fundKey = data.funds.length === 1 ? data.funds[0].id : 'all';
      }
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      loading = false;
    }
  }

  $effect(() => {
    void load(horizon); // reload when the horizon changes
  });

  const fund = $derived(
    data && fundKey !== 'all' && fundKey !== null
      ? (data.funds.find((f) => f.id === fundKey) ?? null)
      : null,
  );
  const scenarios = $derived(fund ? fund.scenarios : (data?.total ?? []));
  const mode = $derived({ real, afterTax });
  const chart = $derived(scenarioSeries(scenarios, mode));
  const invested = $derived(investedValues(scenarios));
  const bands = $derived(fund?.bands ? bandSeries(fund, chart.labels) : null);
  const eur = (v: number) => formatEuro(String(v));
  const taxOff = $derived(data ? Number(data.settings.tax_rate) === 0 : true);
  const gap = $derived(fund ? emptyMonthsAhead(fund) : 0);

  const ends = $derived(
    Object.fromEntries(
      scenarios.map((s) => [s.name, s.points[s.points.length - 1]] as const),
    ) as Record<string, (typeof scenarios)[number]['points'][number] | undefined>,
  );
  const endValue = (name: string): string => {
    const p = ends[name];
    return p ? p[valueKey(mode)] : '0';
  };
  const signed = (v: string) => (Number(v) > 0 ? `+${formatEuro(v)}` : formatEuro(v));
</script>

<section aria-labelledby="proj-title">
  <header class="bar">
    <h2 id="proj-title">Projections</h2>
    <label>
      Fund
      <select bind:value={fundKey} disabled={!data}>
        {#if data && data.funds.length > 1}<option value="all">All funds</option>{/if}
        {#each data?.funds ?? [] as f (f.id)}
          <option value={f.id}>{f.name}</option>
        {/each}
      </select>
    </label>
    <label>
      Horizon
      <select bind:value={horizon}>
        {#each HORIZONS as h (h)}
          <option value={h}>{h} years</option>
        {/each}
      </select>
    </label>
    <label>
      <input type="checkbox" bind:checked={real} />
      In today's money
    </label>
    <label title={taxOff ? 'Set a tax rate under Assumptions to use this' : ''}>
      <input type="checkbox" bind:checked={afterTax} disabled={taxOff} />
      After tax
    </label>
  </header>

  {#if error}
    <p class="error" role="alert">{error}</p>
  {/if}

  {#if data}
    <ProjectionSettingsForm settings={data.settings} onsaved={load} />

    {#if data.funds.length === 0}
      <p>No market-valued funds found in the backup.</p>
    {:else}
      {#if fund}
        <PlanForm {fund} defaultReturn={data.settings.default_annual_return} onchanged={load} />
        {#if gap > 0}
          <p class="notice warn" role="note">
            Bluecoins has no scheduled contributions to {fund.name} in {gap} of the next 12 months, so
            those months assume none. Set a monthly contribution above to plan for them.
          </p>
        {/if}
      {/if}

      <div class="cards">
        <article class="card main">
          <h3>Base case in {data.horizon_years} years</h3>
          <p class="value">{formatEuro(endValue('base'))}</p>
          <p class="hint">
            {real ? "in today's money" : 'nominal'}{afterTax ? ', after tax' : ''}
          </p>
        </article>
        <article class="card">
          <h3>Range</h3>
          <p class="value small">
            {formatEuro(endValue('pessimistic'))} – {formatEuro(endValue('optimistic'))}
          </p>
          <p class="hint">pessimistic to optimistic</p>
        </article>
        <article class="card">
          <h3>Own contributions by then</h3>
          <p class="value">{formatEuro(ends.base?.invested ?? '0')}</p>
          <p class="hint">
            gain from returns, base:
            <span
              class:neg={isNegative(
                String(Number(ends.base?.value ?? 0) - Number(ends.base?.invested ?? 0)),
              )}
            >
              {signed(String(Number(ends.base?.value ?? 0) - Number(ends.base?.invested ?? 0)))}
            </span>
          </p>
        </article>
        {#if fund?.target}
          <article class="card">
            <h3>Target {formatEuro(fund.target.target_value)}</h3>
            <ul class="plain">
              {#each Object.entries(fund.target.months_to_target) as [name, m] (name)}
                <li>{SCENARIO_LABELS[name] ?? name}: {monthsLabel(m)}</li>
              {/each}
            </ul>
            {#if fund.target.required_monthly !== null && fund.target.target_date}
              <p class="hint">
                {formatEuro(fund.target.required_monthly)} a month reaches it by
                {fund.target.target_date} at the base return
              </p>
            {/if}
          </article>
        {/if}
      </div>

      <div class="charts">
        <ChartFrame
          title="Projected value"
          subtitle="{real ? "today's money" : 'nominal'}{afterTax ? ', after tax' : ''}"
          legend={chart.series.map((s) => ({ name: s.name, color: s.color }))}
          table={tableOf(
            chart.labels,
            [
              ...chart.series.map((s) => ({ name: s.name, values: s.values })),
              { name: 'Own contributions (base)', values: invested },
            ],
            eur,
          )}
          {loading}
        >
          <LineChart
            labels={chart.labels}
            series={chart.series}
            format={eur}
            ariaLabel="Projected value of {fund ? fund.name : 'all funds'} in three scenarios"
          />
        </ChartFrame>

        {#if bands && fund}
          <ChartFrame
            title="Range from the fund's own history"
            subtitle="nominal; resamples its {fund.history_months} monthly returns 2,000 times"
            legend={bands.series.map((s) => ({ name: s.name, color: s.color }))}
            table={tableOf(
              bands.labels,
              bands.series.map((s) => ({ name: s.name, values: s.values })),
              eur,
            )}
            {loading}
          >
            <LineChart
              labels={bands.labels}
              series={bands.series}
              format={eur}
              ariaLabel="Simulated range of {fund.name}"
            />
          </ChartFrame>
        {/if}
      </div>

      {#if bands}
        <p class="notice">
          With only {fund?.history_months} months of history this range understates real uncertainty:
          it can only repeat what has already happened. Treat it as a rough band, not a forecast.
        </p>
      {/if}

      {#if fund}
        <div class="scroll">
          <table>
            <caption>Year by year, base case (nominal)</caption>
            <thead>
              <tr>
                <th scope="col">Year</th>
                <th scope="col" class="num">Contributions</th>
                <th scope="col" class="num">Start of year</th>
                <th scope="col" class="num">End of year</th>
                <th scope="col" class="num">Gain from returns</th>
                <th scope="col" class="num">Own money in total</th>
              </tr>
            </thead>
            <tbody>
              {#each fund.yearly as y (y.year)}
                <tr>
                  <th scope="row">{y.year}</th>
                  <td class="num">{formatEuro(y.contributions)}</td>
                  <td class="num">{formatEuro(y.start_value)}</td>
                  <td class="num">{formatEuro(y.end_value)}</td>
                  <td class="num" class:neg={isNegative(y.gain)}>{signed(y.gain)}</td>
                  <td class="num">{formatEuro(y.end_invested)}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      {/if}

      <p class="notice">
        Projected returns are assumptions, not predictions: they are net of fees, compound monthly
        and use the contributions above. Inflation and the tax rate come from Assumptions. Last real
        transaction: {data.as_of}.
      </p>
    {/if}
  {:else if !error}
    <p>Loading…</p>
  {/if}
</section>
