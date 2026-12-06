<script lang="ts">
  import {
    getBonusLoans,
    getMortgageBonus,
    putMortgageBonus,
    type BonusLoanChoice,
    type MortgageBonus,
  } from './api';
  import BonusEditor from './BonusEditor.svelte';
  import { formatEuro, formatPercent, isNegative } from './format';
  import { dateLabel } from './loans';
  import {
    advice,
    conditionNote,
    groupLabel,
    points,
    sameSet,
    savedSelection,
    scenarios,
    scheduleNote,
    valueLabel,
    withSelection,
  } from './mortgageBonus';

  let loans = $state<BonusLoanChoice[]>([]);
  let loanId = $state<number | null>(null);
  let data = $state<MortgageBonus | null>(null);
  let kept = $state<Set<number>>(new Set());
  let error = $state('');
  let message = $state('');
  let loading = $state(false);

  $effect(() => {
    getBonusLoans()
      .then((all) => {
        loans = all;
        loanId = all[0]?.account_id ?? null;
      })
      .catch((e: unknown) => (error = e instanceof Error ? e.message : String(e)));
  });

  async function load(id: number, selected: number[] | null = null) {
    loading = true;
    error = '';
    try {
      const next = await getMortgageBonus(id, selected);
      data = next;
      if (selected === null) kept = savedSelection(next);
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      loading = false;
    }
  }

  $effect(() => {
    if (loanId !== null) void load(loanId);
  });

  function toggle(id: number) {
    const ids = kept.has(id) ? [...kept].filter((x) => x !== id) : [...kept, id];
    const next = new Set(ids);
    kept = next;
    if (loanId !== null) void load(loanId, [...next]);
  }

  async function saveSelection() {
    if (!data || loanId === null) return;
    try {
      data = await putMortgageBonus(loanId, withSelection(data, kept));
      kept = savedSelection(data);
      message = 'Selection saved.';
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  }

  function edited(next: MortgageBonus | null) {
    if (next) {
      data = next;
      kept = savedSelection(next);
    } else if (loanId !== null) {
      void load(loanId);
    }
  }

  const changed = $derived(data ? !sameSet(kept, savedSelection(data)) : false);
  const rows = $derived(data ? scenarios(data) : []);
  const balances = $derived(new Map((data?.accounts ?? []).map((a) => [a.id, a.balance])));
  const tip = $derived(data ? advice(data) : null);
  const signed = (v: string) => (Number(v) > 0 ? `+${formatEuro(v)}` : formatEuro(v));
</script>

<section aria-labelledby="bonus-title">
  <header class="bar">
    <h2 id="bonus-title">Mortgage bonus</h2>
    {#if loans.length > 1}
      <label>
        Loan
        <select bind:value={loanId}>
          {#each loans as l (l.account_id)}
            <option value={l.account_id}>{l.name}</option>
          {/each}
        </select>
      </label>
    {/if}
  </header>

  {#if error}
    <p class="error" role="alert">{error}</p>
  {/if}
  {#if loans.length === 0 && !error}
    <p>No mortgage or loan accounts found in the backup.</p>
  {/if}

  {#if data}
    {#each data.warnings as w (w)}
      <p class="notice warn" role="note">{w}</p>
    {/each}

    {#if data.loan}
      {@const l = data.loan}
      <div class="cards">
        <article class="card main">
          <h3>Outstanding</h3>
          <p class="value">{formatEuro(l.balance)}</p>
          <p class="hint">{l.payments_left} payments left, last in {dateLabel(l.payoff_date)}</p>
        </article>
        <article class="card">
          <h3>Rate today</h3>
          <p class="value">{formatPercent(l.current_rate)}</p>
          <p class="hint">payment {formatEuro(l.current_payment)}</p>
        </article>
        {#if data.selection && data.terms}
          {@const s = data.selection}
          <article class="card">
            <h3>Rate with your selection</h3>
            <p class="value">{formatPercent(s.rate)}</p>
            <p class="hint">
              {formatPercent(data.terms.base_rate)} minus {points(s.points)} points, from {dateLabel(
                data.terms.bonus_from,
              )}
            </p>
          </article>
          <article class="card">
            <h3>Each month</h3>
            <p class="value">{formatEuro(s.monthly_total)}</p>
            <p class="hint">
              payment {formatEuro(s.payment)} + products {formatEuro(s.products_monthly)}
            </p>
          </article>
          <article class="card">
            <h3>Cost to the end</h3>
            <p class="value">{formatEuro(s.total_to_end)}</p>
            <p class="hint">
              interest {formatEuro(s.interest_to_end)} + products {formatEuro(
                s.products_to_end,
              )}{Number(s.discount_to_end) > 0
                ? ` (after ${formatEuro(s.discount_to_end)} of bundle discount)`
                : ''}
            </p>
          </article>
        {/if}
      </div>
    {/if}

    {#if data.terms && data.products.length}
      <h3>Your options</h3>
      <div class="scroll">
        <table class="wide">
          <caption>
            Tick the products you would keep: the figures update without saving. The value of each
            product is what keeping it saves (or costs) given the rest of your selection: the
            interest its points save minus its cost, to the end of the loan.
          </caption>
          <thead>
            <tr>
              <th scope="col">Keep</th>
              <th scope="col">Product</th>
              <th scope="col" class="num">Points</th>
              <th scope="col" class="num">Cost a year</th>
              <th scope="col" class="num">Adds now</th>
              <th scope="col" class="num">First year</th>
              <th scope="col" class="num">To the end</th>
            </tr>
          </thead>
          <tbody>
            {#each data.products as p (p.id)}
              {@const note = conditionNote(p, balances)}
              <tr>
                <td>
                  <input
                    type="checkbox"
                    aria-label="Keep {p.name}"
                    checked={p.always || kept.has(p.id)}
                    disabled={p.always || loading}
                    onchange={() => toggle(p.id)}
                  />
                </td>
                <th scope="row">
                  {p.name}
                  <span class="hint">
                    · {groupLabel(p.group)}{p.always ? ' · always kept' : ''}{p.bundled
                      ? ' · in the bundle'
                      : ''}
                  </span>
                  {#if note}<span class="step-note-text">{note}</span>{/if}
                </th>
                <td class="num">{points(p.points ?? '0')}</td>
                <td class="num">
                  {formatEuro(p.annual_cost ?? '0')}
                  {#if scheduleNote(p, data.loan?.payoff_date ?? null)}
                    <span class="step-note-text">
                      {scheduleNote(p, data.loan?.payoff_date ?? null)}
                    </span>
                  {/if}
                  {#if Number(p.cost_if_dropped) > 0}
                    <span class="step-note-text">
                      {formatEuro(p.cost_if_dropped ?? '0')} if dropped
                    </span>
                  {/if}
                </td>
                {#if p.value}
                  <td class="num">{points(p.value.points_added)}</td>
                  <td class="num" class:neg={isNegative(p.value.value_first_year)}>
                    {signed(p.value.value_first_year)}
                  </td>
                  <td class="num" class:neg={isNegative(p.value.value_to_end)}>
                    {signed(p.value.value_to_end)}
                    <span class="step-note-text">{valueLabel(p.value.value_to_end)}</span>
                  </td>
                {:else}
                  <td class="num">{points(p.points ?? '0')}</td>
                  <td class="num hint" colspan="2">always kept</td>
                {/if}
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
      <div class="actions">
        {#if changed}
          <button type="button" onclick={saveSelection}>Save this selection</button>
          <button type="button" onclick={() => loanId !== null && void load(loanId)}>
            Back to the saved one
          </button>
        {/if}
        <span class="ok" role="status">{message}</span>
      </div>

      {#if tip}
        <p class="notice" role="note">{tip}</p>
      {/if}

      <h3>Side by side</h3>
      <div class="scroll">
        <table class="wide">
          <caption>
            Each choice held until the loan ends. Costs count the interest still to pay and what the
            products cost (or what you would still pay without them).
          </caption>
          <thead>
            <tr>
              <th scope="col">Choice</th>
              <th scope="col" class="num">Points</th>
              <th scope="col" class="num">Rate</th>
              <th scope="col" class="num">Payment</th>
              <th scope="col" class="num">Each month</th>
              <th scope="col" class="num">First year</th>
              <th scope="col" class="num">To the end</th>
              <th scope="col" class="num">vs your selection</th>
            </tr>
          </thead>
          <tbody>
            {#each rows as r (r.key)}
              {@const diff = data.selection
                ? (Number(r.outcome.total_to_end) - Number(data.selection.total_to_end)).toFixed(2)
                : '0'}
              <tr>
                <th scope="row">
                  {r.label}
                  {#if r.key !== 'selection'}
                    <span class="step-note-text">
                      {r.outcome.kept
                        .map((id) => data?.products.find((p) => p.id === id)?.name)
                        .filter(Boolean)
                        .join(', ') || 'nothing'}
                    </span>
                  {/if}
                </th>
                <td class="num">{points(r.outcome.points)}</td>
                <td class="num">{formatPercent(r.outcome.rate)}</td>
                <td class="num">{formatEuro(r.outcome.payment)}</td>
                <td class="num">{formatEuro(r.outcome.monthly_total)}</td>
                <td class="num">{formatEuro(r.outcome.first_year_total)}</td>
                <td class="num">{formatEuro(r.outcome.total_to_end)}</td>
                <td class="num" class:neg={Number(diff) > 0}>
                  {r.key === 'selection' ? '—' : signed(diff)}
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
      <p class="notice">
        The bank checks the products once a year and resets the rate and the payment for the next
        twelve months, keeping the end date; here each choice is held to the end. Premiums follow
        each product's schedule by year when it has one, otherwise they stay as they are today. The
        value of the cover itself (life, home, health) is not priced: a product that costs more than
        it saves can still be worth keeping for what it covers.
      </p>
    {/if}

    <BonusEditor {data} onsaved={edited} />
  {/if}
</section>
