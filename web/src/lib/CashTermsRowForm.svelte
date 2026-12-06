<script lang="ts">
  import { deleteCashTerms, putCashTerms, type CashTermsRow, type PlanOption } from './api';
  import { parseAmount, percentToRatio, ratioToPercent } from './projections';

  let {
    option,
    terms,
    onchanged,
  }: { option: PlanOption; terms: CashTermsRow | undefined; onchanged: () => void } = $props();

  let rate = $state('');
  let nextRate = $state('');
  let nextDate = $state('');
  let cap = $state('');
  let tax = $state('');
  let message = $state('');
  let failed = $state(false);
  let shownKey = $state('');

  // Follow the saved terms; keep the message unless a different account is shown.
  $effect(() => {
    rate = ratioToPercent(terms?.rate ?? null);
    nextRate = ratioToPercent(terms?.next_rate ?? null);
    nextDate = terms?.next_rate_date ?? '';
    cap = terms?.cap ?? '';
    tax = terms && Number(terms.tax_rate) !== 0 ? ratioToPercent(terms.tax_rate) : '';
    if (String(option.id) !== shownKey) {
      shownKey = String(option.id);
      message = '';
    }
  });

  const blank = (text: string) => text.trim() === '';

  async function save(event: SubmitEvent) {
    event.preventDefault();
    const annual = percentToRatio(rate);
    const next = percentToRatio(nextRate);
    const limit = parseAmount(cap);
    const taxRatio = blank(tax) ? '0' : percentToRatio(tax);
    if (taxRatio === null || Number(taxRatio) < 0 || Number(taxRatio) >= 1) {
      failed = true;
      message = 'Tax on the interest is a percentage between 0 and 100.';
      return;
    }
    if (annual === null) {
      failed = true;
      message = 'Enter the current rate (0 if it pays nothing).';
      return;
    }
    if (
      (!blank(nextRate) && next === null) ||
      (!blank(cap) && limit === null) ||
      blank(nextRate) !== (nextDate === '')
    ) {
      failed = true;
      message = 'A later rate needs both its rate and the date it starts; use plain numbers.';
      return;
    }
    try {
      await putCashTerms(option.id, {
        rate: annual,
        next_rate: next,
        next_rate_date: nextDate === '' ? null : nextDate,
        cap: limit,
        tax_rate: taxRatio,
      });
      failed = false;
      message = 'Saved.';
      onchanged();
    } catch (e) {
      failed = true;
      message = e instanceof Error ? e.message : String(e);
    }
  }

  async function reset() {
    try {
      await deleteCashTerms(option.id);
      failed = false;
      message = 'No interest.';
      onchanged();
    } catch (e) {
      failed = true;
      message = e instanceof Error ? e.message : String(e);
    }
  }
</script>

<form class="cash-row" onsubmit={save} aria-label="Interest on {option.name}">
  <h4>{option.name}</h4>
  <div class="fields">
    <label>
      Rate now (% a year)
      <input inputmode="decimal" bind:value={rate} placeholder="0" />
    </label>
    <label>
      Later rate (%)
      <input inputmode="decimal" bind:value={nextRate} />
    </label>
    <label>
      Later rate starts on
      <input type="date" bind:value={nextDate} />
    </label>
    <label>
      Only the first … € earn interest
      <input inputmode="decimal" bind:value={cap} placeholder="no limit" />
    </label>
    <label>
      Tax on the interest (%)
      <input inputmode="decimal" bind:value={tax} placeholder="0" />
    </label>
  </div>
  <div class="actions">
    <button type="submit">Save</button>
    {#if terms}<button type="button" onclick={reset}>Remove</button>{/if}
    <span class="ok" class:error={failed} role="status">{message}</span>
  </div>
</form>
