<script lang="ts">
  import {
    createAllocationPlan,
    deleteAllocationPlan,
    putPlanningSettings,
    updateAllocationPlan,
    type PlanOption,
    type PlanResult,
  } from './api';
  import { formatEuro } from './format';
  import {
    allowedOptions,
    canHaveBonus,
    kindInfo,
    MAX_NOTE_LENGTH,
    moveStep,
    STEP_KINDS,
    toDraft,
    toInputs,
    type StepDraft,
    type StepKind,
  } from './planning';

  let {
    plan,
    options,
    onchanged,
    followed = false,
  }: {
    /** The saved plan, or null for a new one. */
    plan: PlanResult | null;
    options: PlanOption[];
    onchanged: () => void;
    /** True when this is the plan you chose to follow. */
    followed?: boolean;
  } = $props();

  let name = $state('');
  let drafts = $state<StepDraft[]>([]);
  let message = $state('');
  let failed = $state(false);
  let savedKey = $state<string | null>(null);

  // Reset the editor when the saved plan changes (another plan, or after saving), but not when
  // some other plan is saved and the list reloads: edits in progress stay.
  $effect(() => {
    const key = plan ? JSON.stringify([plan.id, plan.name, plan.steps]) : 'new';
    if (key !== savedKey) {
      savedKey = key;
      name = plan?.name ?? '';
      drafts = plan ? plan.steps.map(toDraft) : [];
    }
  });

  const accountsFor = (kind: StepKind) => allowedOptions(kind, options);
  /** A transfer takes its money from cash or a fund, never from a loan. */
  const sourcesFor = () => allowedOptions('min_balance', options);

  function addStep() {
    const first = accountsFor('min_balance')[0];
    drafts.push({
      kind: 'min_balance',
      accountId: first?.id ?? null,
      sourceId: null,
      start: '',
      backupId: null,
      note: '',
      amount: '',
      bonus: '',
    });
  }

  function changeKind(draft: StepDraft, kind: StepKind) {
    draft.kind = kind;
    const allowed = accountsFor(kind);
    if (!allowed.some((o) => o.id === draft.accountId)) draft.accountId = allowed[0]?.id ?? null;
    if (kind === 'transfer' && draft.sourceId === null) {
      draft.sourceId = sourcesFor()[0]?.id ?? null;
    }
  }

  function example() {
    const cash = accountsFor('min_balance').find((o) => o.kind === 'cash');
    const fund = accountsFor('rest').find((o) => o.kind === 'fund');
    const loan = accountsFor('loan')[0];
    drafts = [
      ...(cash
        ? [
            {
              kind: 'min_balance',
              accountId: cash.id,
              amount: '1000',
              bonus: '',
              sourceId: null,
              start: '',
              backupId: null,
              note: '',
            } as StepDraft,
          ]
        : []),
      ...(loan
        ? [
            {
              kind: 'loan',
              accountId: loan.id,
              amount: '',
              bonus: '',
              sourceId: null,
              start: '',
              backupId: null,
              note: '',
            } as StepDraft,
          ]
        : []),
      ...(fund
        ? [
            {
              kind: 'rest',
              accountId: fund.id,
              amount: '',
              bonus: '',
              sourceId: null,
              start: '',
              backupId: null,
              note: '',
            } as StepDraft,
          ]
        : []),
    ];
    if (name.trim() === '') name = 'Buffer, then the loan, then invest';
  }

  async function save(event: SubmitEvent) {
    event.preventDefault();
    const built = toInputs(drafts, options);
    if ('error' in built || name.trim() === '') {
      failed = true;
      message = 'error' in built ? built.error : 'Give the plan a name.';
      return;
    }
    try {
      const body = { name: name.trim(), steps: built.steps };
      if (plan) await updateAllocationPlan(plan.id as number, body);
      else await createAllocationPlan(body);
      failed = false;
      message = 'Saved.';
      if (!plan) {
        name = '';
        drafts = [];
      }
      onchanged();
    } catch (e) {
      failed = true;
      message = e instanceof Error ? e.message : String(e);
    }
  }

  async function duplicate() {
    const built = toInputs(drafts, options);
    if ('error' in built) {
      failed = true;
      message = built.error;
      return;
    }
    try {
      await createAllocationPlan({ name: `${name.trim() || 'Plan'} (copy)`, steps: built.steps });
      failed = false;
      message = 'Copied.';
      onchanged();
    } catch (e) {
      failed = true;
      message = e instanceof Error ? e.message : String(e);
    }
  }

  async function follow(on: boolean) {
    if (!plan) return;
    try {
      await putPlanningSettings({ activePlanId: on ? (plan.id as number) : null });
      onchanged();
    } catch (e) {
      failed = true;
      message = e instanceof Error ? e.message : String(e);
    }
  }

  async function remove() {
    if (!plan) return;
    try {
      await deleteAllocationPlan(plan.id as number);
      onchanged();
    } catch (e) {
      failed = true;
      message = e instanceof Error ? e.message : String(e);
    }
  }
</script>

<details class="panel" open={plan === null}>
  <summary>
    {plan ? plan.name : 'New plan'}
    {#if plan}
      <span class="badge">
        #{plan.summary.rank} · {formatEuro(plan.summary.final_wealth)}
      </span>
      {#if followed}<span class="badge followed">In use</span>{/if}
    {/if}
  </summary>
  <form onsubmit={save}>
    <label class="inline">
      Name
      <input class="plan-name" bind:value={name} maxlength="80" />
    </label>

    <table class="steps">
      <caption class="sr-only">Steps, served in this order every month</caption>
      <thead>
        <tr>
          <th scope="col">#</th>
          <th scope="col">What to do with the money</th>
          <th scope="col">Account</th>
          <th scope="col">Amount</th>
          <th scope="col"><span class="sr-only">Move or remove</span></th>
        </tr>
      </thead>
      <tbody>
        {#each drafts as draft, i (i)}
          {@const info = kindInfo(draft.kind)}
          {@const option = options.find((o) => o.id === draft.accountId)}
          <tr>
            <th scope="row">{i + 1}</th>
            <td>
              <select
                aria-label="Step {i + 1} action"
                value={draft.kind}
                onchange={(e) => changeKind(draft, e.currentTarget.value as StepKind)}
                title={info.help}
              >
                {#each STEP_KINDS as k (k.value)}
                  <option value={k.value}>{k.label}</option>
                {/each}
              </select>
              <input
                class="step-note"
                aria-label="Step {i + 1} note"
                placeholder="Note (optional)"
                maxlength={MAX_NOTE_LENGTH}
                bind:value={draft.note}
              />
            </td>
            <td>
              {#if draft.kind === 'transfer'}
                <label class="inline">
                  From
                  <select aria-label="Step {i + 1} source account" bind:value={draft.sourceId}>
                    {#each sourcesFor() as o (o.id)}
                      <option value={o.id}>{o.name}</option>
                    {/each}
                  </select>
                </label>
                <label class="inline">
                  To
                  <select aria-label="Step {i + 1} account" bind:value={draft.accountId}>
                    {#each accountsFor(draft.kind) as o (o.id)}
                      <option value={o.id}>{o.name}</option>
                    {/each}
                  </select>
                </label>
              {:else}
                <select aria-label="Step {i + 1} account" bind:value={draft.accountId}>
                  {#each accountsFor(draft.kind) as o (o.id)}
                    <option value={o.id}>{o.name}</option>
                  {/each}
                </select>
              {/if}
              {#if (draft.kind === 'transfer' || draft.kind === 'inflow') && option?.kind === 'loan'}
                <label class="inline">
                  Anything left over goes to
                  <select aria-label="Step {i + 1} backup account" bind:value={draft.backupId}>
                    <option value={null}>stays as cash, unassigned</option>
                    {#each sourcesFor() as o (o.id)}
                      <option value={o.id}>{o.name}</option>
                    {/each}
                  </select>
                </label>
              {/if}
            </td>
            <td>
              {#if info.amountLabel}
                <input
                  aria-label="Step {i + 1}: {info.amountLabel}"
                  inputmode="decimal"
                  placeholder={info.amountLabel}
                  bind:value={draft.amount}
                />
              {:else}
                <span class="hint">—</span>
              {/if}
              {#if draft.kind === 'transfer' || draft.kind === 'inflow'}
                <label class="bonus">
                  {draft.kind === 'inflow' ? 'Arrives on' : 'On or after (empty = now)'}
                  <input
                    type="date"
                    aria-label="Step {i + 1}: the month it happens"
                    bind:value={draft.start}
                  />
                </label>
              {/if}
              {#if canHaveBonus(draft.kind, option)}
                <label class="bonus">
                  Bonus a month (€)
                  <input
                    aria-label="Step {i + 1}: bonus a month (€)"
                    inputmode="decimal"
                    placeholder="none"
                    bind:value={draft.bonus}
                    title="Earned only in months the full amount is invested, e.g. a saveback."
                  />
                </label>
                {#if option?.suggested_bonus && draft.bonus !== option.suggested_bonus}
                  <button
                    type="button"
                    class="link"
                    onclick={() => (draft.bonus = option.suggested_bonus ?? '')}
                  >
                    Use {formatEuro(option.suggested_bonus)} (your typical saveback)
                  </button>
                {/if}
              {/if}
            </td>
            <td class="rowbtns">
              <button
                type="button"
                aria-label="Move step {i + 1} up"
                disabled={i === 0}
                onclick={() => (drafts = moveStep(drafts, i, -1))}
              >
                ↑
              </button>
              <button
                type="button"
                aria-label="Move step {i + 1} down"
                disabled={i === drafts.length - 1}
                onclick={() => (drafts = moveStep(drafts, i, 1))}
              >
                ↓
              </button>
              <button
                type="button"
                aria-label="Remove step {i + 1}"
                onclick={() => drafts.splice(i, 1)}
              >
                ✕
              </button>
            </td>
          </tr>
        {:else}
          <tr>
            <td colspan="5" class="hint">
              No steps yet. Each month the surplus goes down this list in order.
            </td>
          </tr>
        {/each}
      </tbody>
    </table>

    <div class="actions">
      <button type="button" onclick={addStep}>Add a step</button>
      {#if drafts.length === 0}
        <button type="button" onclick={example}>Start from an example</button>
      {/if}
      <button type="submit">{plan ? 'Save plan' : 'Create plan'}</button>
      {#if plan}
        <button type="button" onclick={() => follow(!followed)}>
          {followed ? 'Stop following' : 'Use this plan'}
        </button>
        <button type="button" onclick={duplicate}>Duplicate</button>
        <button type="button" onclick={remove}>Delete</button>
      {/if}
      <span class="ok" class:error={failed} role="status">{message}</span>
    </div>
  </form>
</details>
