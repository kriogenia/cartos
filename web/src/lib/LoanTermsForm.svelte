<script lang="ts">
  import { deleteLoanTerms, putLoanTerms, type Loan } from './api';
  import { parseAmount, percentToRatio, ratioToPercent } from './projections';

  let { loan, onchanged }: { loan: Loan; onchanged: () => void } = $props();

  let rate = $state('');
  let payment = $state('');
  let unbonified = $state('');
  let insurance = $state('');
  let maturity = $state('');
  let message = $state('');
  let failed = $state(false);
  let shownLoan = $state<number | null>(null);
  // Open by default only while the loan has no schedule (it needs terms); after that it stays
  // as the user leaves it, so saving never makes the form collapse.
  let open = $state(false);

  $effect(() => {
    rate = ratioToPercent(loan.terms?.annual_rate ?? null);
    payment = loan.terms?.monthly_payment ?? '';
    unbonified = ratioToPercent(loan.terms?.unbonified_rate ?? null);
    insurance = loan.terms?.insurance_monthly ?? '';
    maturity = loan.terms?.maturity_date ?? '';
    if (loan.id !== shownLoan) {
      shownLoan = loan.id;
      message = '';
      open = loan.baseline === null;
    }
  });

  const empty = (text: string) => text.trim() === '';

  async function save(event: SubmitEvent) {
    event.preventDefault();
    const terms = {
      annual_rate: percentToRatio(rate),
      monthly_payment: parseAmount(payment),
      unbonified_rate: percentToRatio(unbonified),
      insurance_monthly: parseAmount(insurance),
      maturity_date: maturity === '' ? null : maturity,
    };
    const bad =
      (!empty(rate) && terms.annual_rate === null) ||
      (!empty(payment) && terms.monthly_payment === null) ||
      (!empty(unbonified) && terms.unbonified_rate === null) ||
      (!empty(insurance) && terms.insurance_monthly === null);
    if (bad) {
      failed = true;
      message = 'Use plain numbers (for example 2.2 or 598.03).';
      return;
    }
    try {
      await putLoanTerms(loan.id, terms);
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
      await deleteLoanTerms(loan.id);
      failed = false;
      message = 'Back to what Bluecoins says.';
      onchanged();
    } catch (e) {
      failed = true;
      message = e instanceof Error ? e.message : String(e);
    }
  }
</script>

<details class="panel" bind:open>
  <summary>Terms of {loan.name}</summary>
  <form onsubmit={save}>
    <p class="panel-note">
      Leave a field empty to use what Bluecoins says. "Annual rate" is the rate you pay now (with
      the bonus, if any); the unbonified rate and the monthly cost of the required products unlock
      the insurance break-even.
    </p>
    <div class="fields">
      <label>
        Annual rate (TIN, %)
        <input inputmode="decimal" bind:value={rate} placeholder="inferred" />
      </label>
      <label>
        Date of the last payment
        <input type="date" bind:value={maturity} />
      </label>
      <label>
        Total monthly payment (€)
        <input inputmode="decimal" bind:value={payment} placeholder="from the schedule" />
      </label>
      <label>
        Rate without the bonus (%)
        <input inputmode="decimal" bind:value={unbonified} />
      </label>
      <label>
        Products required for the bonus (€ a month)
        <input inputmode="decimal" bind:value={insurance} />
      </label>
    </div>
    <div class="actions">
      <button type="submit">Save terms</button>
      {#if loan.terms}
        <button type="button" onclick={reset}>Reset</button>
      {/if}
      <span class="ok" class:error={failed} role="status">{message}</span>
    </div>
  </form>
</details>
