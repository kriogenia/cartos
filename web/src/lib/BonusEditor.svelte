<script lang="ts">
  import { deleteMortgageBonus, putMortgageBonus, type MortgageBonus } from './api';
  import { formatEuro } from './format';
  import {
    emptyTerms,
    fromSuggestion,
    GROUPS,
    newProduct,
    toConfigInput,
    toProductDraft,
    toTermsDraft,
    type ProductDraft,
    type TermsDraft,
  } from './mortgageBonus';
  import { moveStep } from './planning';

  let { data, onsaved }: { data: MortgageBonus; onsaved: (next: MortgageBonus | null) => void } =
    $props();

  // Filled by the effect below (and refilled when the saved data changes).
  let terms = $state<TermsDraft>(emptyTerms());
  let drafts = $state<ProductDraft[]>([]);
  let message = $state('');
  let failed = $state(false);
  let savedKey = $state('');

  // Reset the forms when another loan is shown or after saving, not while you type.
  $effect(() => {
    const key = JSON.stringify([data.account_id, data.terms, data.products.map((p) => p.id)]);
    if (key !== savedKey) {
      savedKey = key;
      terms = toTermsDraft(data);
      drafts = data.products.map(toProductDraft);
    }
  });

  async function save(event: SubmitEvent) {
    event.preventDefault();
    const built = toConfigInput(terms, drafts);
    if ('error' in built) {
      failed = true;
      message = built.error;
      return;
    }
    try {
      const next = await putMortgageBonus(data.account_id, built.config);
      failed = false;
      message = 'Saved.';
      onsaved(next);
    } catch (e) {
      failed = true;
      message = e instanceof Error ? e.message : String(e);
    }
  }

  async function remove() {
    try {
      await deleteMortgageBonus(data.account_id);
      onsaved(null);
    } catch (e) {
      failed = true;
      message = e instanceof Error ? e.message : String(e);
    }
  }
</script>

<details class="panel" open={data.terms === null}>
  <summary>Bonus terms and products (from the loan contract)</summary>
  <form onsubmit={save}>
    <div class="fields">
      <label>
        Rate without any bonus (%)
        <input inputmode="decimal" bind:value={terms.baseRate} placeholder="e.g. 3.20" />
      </label>
      <label>
        First payment at the bonified rate
        <input type="date" bind:value={terms.bonusFrom} />
      </label>
      <label>
        Maximum bonus (points)
        <input inputmode="decimal" bind:value={terms.totalCap} placeholder="e.g. 1.00" />
      </label>
      {#each GROUPS as g (g.value)}
        <label>
          Cap for {g.label.toLowerCase()} (points)
          {#if g.value === 'income'}
            <input inputmode="decimal" bind:value={terms.incomeCap} placeholder="no cap" />
          {:else if g.value === 'insurance'}
            <input inputmode="decimal" bind:value={terms.insuranceCap} placeholder="no cap" />
          {:else}
            <input inputmode="decimal" bind:value={terms.investmentCap} placeholder="no cap" />
          {/if}
        </label>
      {/each}
      <label>
        Bundle discount tiers (one per line: from € a year, then %)
        <textarea
          rows="4"
          bind:value={terms.bundleTiers}
          placeholder="500,01 3&#10;1000,01 4"
          title="Discount on the combined yearly premiums of the products marked 'in the bundle' (e.g. a bank's insurance payment plan)."
        ></textarea>
      </label>
      <label>
        Bundle needs at least (policies)
        <input inputmode="numeric" bind:value={terms.bundleMinPolicies} />
      </label>
    </div>

    <div class="scroll">
      <table class="steps bonus-products">
        <caption class="sr-only">Products that earn the bonus</caption>
        <thead>
          <tr>
            <th scope="col">Product</th>
            <th scope="col">Points</th>
            <th scope="col">Cost a year (€)</th>
            <th scope="col">Condition</th>
            <th scope="col"><span class="sr-only">Move or remove</span></th>
          </tr>
        </thead>
        <tbody>
          {#each drafts as d, i (i)}
            <tr>
              <td>
                <input aria-label="Product {i + 1} name" bind:value={d.name} maxlength="80" />
                <select aria-label="Product {i + 1} group" bind:value={d.group}>
                  {#each GROUPS as g (g.value)}
                    <option value={g.value}>{g.label}</option>
                  {/each}
                </select>
                <label class="check">
                  <input type="checkbox" bind:checked={d.always} />
                  always kept
                </label>
                <label class="check">
                  <input type="checkbox" bind:checked={d.bundled} />
                  in the bundle discount
                </label>
              </td>
              <td>
                <input
                  aria-label="Product {i + 1} points"
                  inputmode="decimal"
                  placeholder="0.10"
                  bind:value={d.points}
                />
              </td>
              <td>
                <input
                  aria-label="Product {i + 1} cost a year"
                  inputmode="decimal"
                  placeholder="0"
                  bind:value={d.annualCost}
                />
                <details class="schedule">
                  <summary>
                    Premium by year{d.premiums.trim()
                      ? ` (${d.premiums.trim().split('\n').length})`
                      : ''}
                  </summary>
                  <label class="bonus">
                    Renewal date
                    <input
                      type="date"
                      aria-label="Product {i + 1} renewal date"
                      bind:value={d.renewalDate}
                    />
                  </label>
                  <label class="bonus">
                    One year per line (rows pasted from the policy's price table work)
                    <textarea
                      rows="5"
                      aria-label="Product {i + 1} premium by year"
                      placeholder="2026 423,56&#10;2027 432,95"
                      bind:value={d.premiums}></textarea>
                  </label>
                </details>
                <label class="bonus">
                  If dropped, you'd still pay (€ a year)
                  <input
                    aria-label="Product {i + 1} cost a year if dropped"
                    inputmode="decimal"
                    placeholder="0"
                    bind:value={d.costIfDropped}
                    title="Cover you would buy elsewhere instead, e.g. the fire insurance the law requires."
                  />
                </label>
              </td>
              <td>
                {#if d.group === 'investment'}
                  <select aria-label="Product {i + 1} account" bind:value={d.accountId}>
                    <option value={null}>no account</option>
                    {#each data.accounts as a (a.id)}
                      <option value={a.id}>{a.name} ({formatEuro(a.balance)})</option>
                    {/each}
                  </select>
                  <label class="bonus">
                    Earns from a balance of (€)
                    <input
                      aria-label="Product {i + 1} minimum balance"
                      inputmode="decimal"
                      placeholder="none"
                      bind:value={d.minBalance}
                    />
                  </label>
                {:else}
                  <label class="bonus">
                    Premium above (€ a year)
                    <input
                      aria-label="Product {i + 1} minimum premium"
                      inputmode="decimal"
                      placeholder="none"
                      bind:value={d.minPremium}
                    />
                  </label>
                {/if}
              </td>
              <td class="rowbtns">
                <button
                  type="button"
                  aria-label="Move product {i + 1} up"
                  disabled={i === 0}
                  onclick={() => (drafts = moveStep(drafts, i, -1))}
                >
                  ↑
                </button>
                <button
                  type="button"
                  aria-label="Move product {i + 1} down"
                  disabled={i === drafts.length - 1}
                  onclick={() => (drafts = moveStep(drafts, i, 1))}
                >
                  ↓
                </button>
                <button
                  type="button"
                  aria-label="Remove product {i + 1}"
                  onclick={() => drafts.splice(i, 1)}
                >
                  ✕
                </button>
              </td>
            </tr>
          {:else}
            <tr><td colspan="5" class="hint">No products yet.</td></tr>
          {/each}
        </tbody>
      </table>
    </div>

    <div class="actions">
      <button type="button" onclick={() => drafts.push(newProduct())}>Add a product</button>
      {#each data.suggestions as s (s.name)}
        <button type="button" onclick={() => drafts.push(fromSuggestion(s))}>
          Add {s.name} ({formatEuro(s.last_amount)} on {s.last_date})
        </button>
      {/each}
      <button type="submit">Save terms and products</button>
      {#if data.terms}
        <button type="button" onclick={remove}>Delete</button>
      {/if}
      <span class="ok" class:error={failed} role="status">{message}</span>
    </div>
    {#if data.suggestions.length}
      <p class="hint">
        Insurance payments found in Bluecoins use their last payment as the yearly cost: check it,
        and enter the points from the contract.
      </p>
    {/if}
  </form>
</details>
