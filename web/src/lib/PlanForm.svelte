<script lang="ts">
  import { deletePlan, putPlan, type FundProjection } from './api';
  import { formatPercent } from './format';
  import { parseAmount, percentToRatio, ratioToPercent } from './projections';

  let {
    fund,
    defaultReturn,
    onchanged,
  }: { fund: FundProjection; defaultReturn: string; onchanged: () => void } = $props();

  let returnPct = $state('');
  let monthly = $state('');
  let targetValue = $state('');
  let targetDate = $state('');
  let message = $state('');
  let failed = $state(false);

  let shownFund = $state<number | null>(null);

  // Reload the form whenever another fund is shown or the saved plan changes; the status
  // message is only cleared when the fund changes (so "Saved." survives the reload).
  $effect(() => {
    returnPct = ratioToPercent(fund.plan?.annual_return ?? null);
    monthly = fund.plan?.monthly_contribution ?? '';
    targetValue = fund.plan?.target_value ?? '';
    targetDate = fund.plan?.target_date ?? '';
    if (fund.id !== shownFund) {
      shownFund = fund.id;
      message = '';
    }
  });

  async function save(event: SubmitEvent) {
    event.preventDefault();
    const annual = percentToRatio(returnPct);
    const contribution = parseAmount(monthly);
    const target = parseAmount(targetValue);
    if (
      (returnPct.trim() !== '' && annual === null) ||
      (monthly.trim() !== '' && contribution === null) ||
      (targetValue.trim() !== '' && target === null)
    ) {
      failed = true;
      message = 'Use plain numbers (for example 4.5 or 150).';
      return;
    }
    try {
      await putPlan(fund.id, {
        annual_return: annual,
        monthly_contribution: contribution,
        target_value: target,
        target_date: targetDate === '' ? null : targetDate,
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
      await deletePlan(fund.id);
      failed = false;
      message = 'Back to the defaults.';
      onchanged();
    } catch (e) {
      failed = true;
      message = e instanceof Error ? e.message : String(e);
    }
  }
</script>

<details class="panel" open>
  <summary>Plan for {fund.name}</summary>
  <form onsubmit={save}>
    <p class="panel-note">
      Leave a field empty to use the default. Observed over {fund.history_months} months:
      {formatPercent(fund.observed_annualised_return)} a year. That is a reference only; the history is
      too short to predict from.
    </p>
    <div class="fields">
      <label>
        Expected annual return, net of fees (%)
        <input
          inputmode="decimal"
          bind:value={returnPct}
          placeholder="default {ratioToPercent(defaultReturn)}"
        />
      </label>
      <label>
        Monthly contribution (€)
        <input inputmode="decimal" bind:value={monthly} placeholder="from the Bluecoins schedule" />
      </label>
      <label>
        Target value (€)
        <input inputmode="decimal" bind:value={targetValue} />
      </label>
      <label>
        Target date
        <input type="date" bind:value={targetDate} />
      </label>
    </div>
    <div class="actions">
      <button type="submit">Save plan</button>
      {#if fund.plan}
        <button type="button" onclick={reset}>Reset to defaults</button>
      {/if}
      <span class="ok" class:error={failed} role="status">{message}</span>
    </div>
  </form>
</details>
