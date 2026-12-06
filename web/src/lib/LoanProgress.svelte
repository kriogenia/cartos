<script lang="ts">
  import type { Loan } from './api';
  import { formatEuro } from './format';
  import { progress } from './loans';

  let { loan }: { loan: Loan } = $props();

  const p = $derived(progress(loan));
  const shown = $derived(p.segments.filter((s) => s.amount > 0));
  const paidShare = $derived(p.total > 0 ? Math.round((p.paid / p.total) * 100) : 0);
  const unknownInterest = $derived(!loan.baseline?.repaid && Number(loan.outstanding) > 0);
  const summary = $derived(
    `${formatEuro(String(p.paid))} paid of ${formatEuro(String(p.total))}: ` +
      shown.map((s) => `${s.label.toLowerCase()} ${formatEuro(String(s.amount))}`).join(', '),
  );
</script>

{#if p.total > 0}
  <figure class="progress">
    <figcaption>
      Paid so far: {formatEuro(String(p.paid))} of {formatEuro(String(p.total))}
      <span class="hint">({paidShare}% of what the loan costs in total)</span>
    </figcaption>
    <div class="stack" role="img" aria-label={summary}>
      {#each shown as s (s.key)}
        <span
          class="seg {s.key}"
          style:flex-basis="{s.share}%"
          title="{s.label}: {formatEuro(String(s.amount))}"
        >
          {#if s.share >= 12}{formatEuro(String(s.amount))}{/if}
        </span>
      {/each}
    </div>
    <ul class="legend">
      {#each p.segments as s (s.key)}
        <li>
          <span class="key bar swatch {s.key}"></span>
          {s.label}: {formatEuro(String(s.amount))}
        </li>
      {/each}
    </ul>
    {#if unknownInterest}
      <p class="hint">
        The interest still to pay is unknown until the payment repays the loan, so it is not in the
        bar.
      </p>
    {/if}
  </figure>
{/if}
