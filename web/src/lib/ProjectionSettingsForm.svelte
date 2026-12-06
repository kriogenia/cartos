<script lang="ts">
  import { putProjectionSettings, type ProjectionSettings } from './api';
  import { percentToRatio, ratioToPercent } from './projections';

  let { settings, onsaved }: { settings: ProjectionSettings; onsaved: () => void } = $props();

  let defaultReturn = $state('');
  let spread = $state('');
  let inflation = $state('');
  let tax = $state('');
  let message = $state('');
  let failed = $state(false);

  // Follow the saved values whenever they change (first load, after a save).
  $effect(() => {
    defaultReturn = ratioToPercent(settings.default_annual_return);
    spread = ratioToPercent(settings.scenario_spread);
    inflation = ratioToPercent(settings.inflation);
    tax = ratioToPercent(settings.tax_rate);
  });

  async function save(event: SubmitEvent) {
    event.preventDefault();
    const values = {
      default_annual_return: percentToRatio(defaultReturn),
      scenario_spread: percentToRatio(spread),
      inflation: percentToRatio(inflation),
      tax_rate: percentToRatio(tax),
    };
    if (Object.values(values).some((v) => v === null)) {
      failed = true;
      message = 'Every field needs a number.';
      return;
    }
    try {
      await putProjectionSettings(values as ProjectionSettings);
      failed = false;
      message = 'Saved.';
      onsaved();
    } catch (e) {
      failed = true;
      message = e instanceof Error ? e.message : String(e);
    }
  }
</script>

<details class="panel">
  <summary>Assumptions for every fund</summary>
  <form onsubmit={save}>
    <p class="panel-note">
      Returns are <strong>net of fees</strong>. A fund's own history is short, so the default is a
      modest figure you choose, not the average of what happened.
    </p>
    <div class="fields">
      <label>
        Default annual return (%)
        <input inputmode="decimal" bind:value={defaultReturn} />
      </label>
      <label>
        Scenario spread (± percentage points)
        <input inputmode="decimal" bind:value={spread} />
      </label>
      <label>
        Inflation (% a year)
        <input inputmode="decimal" bind:value={inflation} />
      </label>
      <label>
        Tax on the gain if sold (%, 0 = off)
        <input inputmode="decimal" bind:value={tax} />
      </label>
    </div>
    <div class="actions">
      <button type="submit">Save assumptions</button>
      <span class="ok" class:error={failed} role="status">{message}</span>
    </div>
  </form>
</details>
