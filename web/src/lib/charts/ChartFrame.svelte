<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { Table } from './series';

  interface LegendItem {
    name: string;
    color: string;
    kind?: 'line' | 'bar';
  }

  let {
    title,
    subtitle = '',
    legend = [],
    table,
    loading = false,
    children,
  }: {
    title: string;
    subtitle?: string;
    legend?: LegendItem[];
    table: Table;
    /** Keeps the previous render at reduced opacity while data reloads. */
    loading?: boolean;
    children: Snippet;
  } = $props();

  const uid = $props.id();
  let showTable = $state(false);
</script>

<figure class="chart-card" class:loading aria-labelledby="{uid}-title">
  <header class="chart-head">
    <div class="chart-title">
      <strong id="{uid}-title">{title}</strong>
      {#if subtitle}<span class="hint">{subtitle}</span>{/if}
    </div>
    <button
      type="button"
      class="link"
      aria-pressed={showTable}
      onclick={() => (showTable = !showTable)}
    >
      {showTable ? 'Show chart' : 'Show table'}
    </button>
  </header>

  {#if legend.length >= 2}
    <ul class="legend" aria-label="Legend">
      {#each legend as item (item.name)}
        <li>
          <span
            class="key"
            class:bar={item.kind === 'bar'}
            style:background={item.color}
            aria-hidden="true"
          ></span>
          {item.name}
        </li>
      {/each}
    </ul>
  {/if}

  {#if showTable}
    <div class="scroll">
      <table>
        <caption class="sr-only">{title}</caption>
        <thead>
          <tr>
            <th scope="col">Period</th>
            {#each table.columns as c (c.name)}
              <th scope="col" class="num">{c.name}</th>
            {/each}
          </tr>
        </thead>
        <tbody>
          {#each table.labels as label, i (i)}
            <tr>
              <th scope="row">{label}</th>
              {#each table.columns as c (c.name)}
                <td class="num">{c.values[i]}</td>
              {/each}
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {:else}
    {@render children()}
  {/if}
</figure>
