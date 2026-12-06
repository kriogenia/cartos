<script lang="ts">
  import { getTreasury, type Treasury, type TreasuryPosition } from './api';
  import { formatEuro, formatPercent, isNegative } from './format';
  import { eventLabel, splitPositions, statusLabel, TYPE_LABELS } from './treasury';

  let data = $state<Treasury | null>(null);
  let error = $state('');

  $effect(() => {
    getTreasury()
      .then((t) => (data = t))
      .catch((e: unknown) => (error = e instanceof Error ? e.message : String(e)));
  });

  const groups = $derived(data ? splitPositions(data.positions) : null);
  const signed = (v: string) => (Number(v) > 0 ? `+${formatEuro(v)}` : formatEuro(v));
  const day = (d: string | null) => d ?? '—';
</script>

{#snippet positionTable(caption: string, rows: TreasuryPosition[])}
  <div class="scroll">
    <table class="wide">
      <caption>{caption}</caption>
      <thead>
        <tr>
          <th scope="col">Position</th>
          <th scope="col">Type</th>
          <th scope="col" class="num">Nominal</th>
          <th scope="col">Bought</th>
          <th scope="col">Matures</th>
          <th scope="col" class="num">Cost</th>
          <th scope="col" class="num">Discount</th>
          <th scope="col" class="num">Coupons</th>
          <th scope="col" class="num">Taxes / fees</th>
          <th scope="col" class="num">Accrued value</th>
          <th scope="col" class="num">Profit to date</th>
          <th scope="col" class="num">Yield / year</th>
          <th scope="col">Status</th>
        </tr>
      </thead>
      <tbody>
        {#each rows as p (p.id)}
          <tr>
            <th scope="row">{p.id}</th>
            <td>{TYPE_LABELS[p.type] ?? p.type}</td>
            <td class="num">{formatEuro(p.nominal)}</td>
            <td>{day(p.bought)}</td>
            <td>
              {day(p.matures)}{#if p.matures_is_estimate}<span class="hint"> (estimated)</span>{/if}
            </td>
            <td class="num">{formatEuro(p.cost)}</td>
            <td class="num">{formatEuro(p.discount)}</td>
            <td class="num">{formatEuro(p.coupons)}</td>
            <td class="num">{formatEuro(String(Number(p.taxes) + Number(p.premium)))}</td>
            <td class="num">{p.matured ? '—' : formatEuro(p.accrued_value)}</td>
            <td class="num" class:neg={isNegative(p.accrued_profit)}>{signed(p.accrued_profit)}</td>
            <td class="num">{formatPercent(p.annual_yield)}</td>
            <td>{statusLabel(p)}</td>
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
{/snippet}

<section aria-labelledby="treasury-title">
  <header class="bar">
    <h2 id="treasury-title">Treasury</h2>
  </header>

  {#if error}
    <p class="error" role="alert">{error}</p>
  {/if}

  {#if data && groups}
    {#if data.positions.length === 0}
      <p>No treasury positions found. Positions are read from the notes of the treasury account.</p>
    {:else}
      <div class="cards">
        <article class="card main">
          <h3>Outstanding nominal</h3>
          <p class="value">{formatEuro(data.summary.outstanding_nominal)}</p>
          <p class="hint">
            worth {formatEuro(data.summary.accrued_value)} today; {formatEuro(
              data.summary.unaccrued_discount,
            )} not earned yet
          </p>
        </article>
        <article class="card">
          <h3>Profit so far</h3>
          <p class="value" class:neg={isNegative(data.summary.accrued_profit)}>
            {signed(data.summary.accrued_profit)}
          </p>
          <p class="hint">earned to date (discount accrued over time + coupons - taxes)</p>
        </article>
        <article class="card">
          <h3>Projected profit</h3>
          <p class="value">{signed(data.summary.projected_profit)}</p>
          <p class="hint">
            if held to maturity ({signed(data.summary.realized_profit)} booked,
            {signed(data.summary.scheduled_profit)} scheduled)
          </p>
        </article>
        <article class="card">
          <h3>Yield</h3>
          <p class="value">{formatPercent(data.summary.annual_yield)}</p>
          <p class="hint">
            per year on average {formatEuro(data.summary.average_nominal)} invested
            {#if data.summary.annual_yield === null}(needs 12+ months){/if}
          </p>
        </article>
        <article class="card">
          <h3>Peak invested</h3>
          <p class="value">{formatEuro(data.summary.peak_nominal)}</p>
          <p class="hint">{data.summary.active} open, {data.summary.matured} matured</p>
        </article>
      </div>

      {@render positionTable('Open positions', groups.open)}
      {#if groups.matured.length > 0}
        {@render positionTable('Matured positions', groups.matured)}
      {/if}

      <div class="columns">
        <div>
          <table>
            <caption>Upcoming</caption>
            <thead>
              <tr>
                <th scope="col">Date</th>
                <th scope="col">Event</th>
                <th scope="col">Position</th>
                <th scope="col" class="num">Amount</th>
              </tr>
            </thead>
            <tbody>
              {#each data.upcoming as u (u.date + u.kind + u.positions.join())}
                <tr>
                  <th scope="row">{u.date}</th>
                  <td>{eventLabel(u.kind)}</td>
                  <td>{u.positions.join(', ')}</td>
                  <td class="num">{formatEuro(u.amount)}</td>
                </tr>
              {:else}
                <tr><td colspan="4">Nothing scheduled.</td></tr>
              {/each}
            </tbody>
          </table>

          <table>
            <caption>Profit by year (as booked in Bluecoins)</caption>
            <thead>
              <tr>
                <th scope="col">Year</th>
                <th scope="col" class="num">Booked</th>
                <th scope="col" class="num">Scheduled</th>
              </tr>
            </thead>
            <tbody>
              {#each data.by_year as y (y.year)}
                <tr>
                  <th scope="row">{y.year}</th>
                  <td class="num" class:neg={isNegative(y.realized)}>{signed(y.realized)}</td>
                  <td class="num">{Number(y.scheduled) === 0 ? '—' : signed(y.scheduled)}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      </div>

      {#if data.unresolved.length > 0}
        <p class="hint">
          Left out, nominal unknown in the notes: {data.unresolved.join(', ')}.
        </p>
      {/if}
    {/if}
  {:else if !error}
    <p>Loading…</p>
  {/if}
</section>
