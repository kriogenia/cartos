<script lang="ts">
  import {
    axisFormatter,
    barPath,
    nearestIndex,
    niceDomain,
    niceTicks,
    scaleLinear,
    tickIndices,
  } from './scale';

  let {
    labels,
    values,
    format,
    axis,
    diverging = false,
    name,
    height = 220,
    ariaLabel,
  }: {
    labels: string[];
    values: (number | null)[];
    /** Formats a value for tooltips and cap labels. */
    format: (v: number) => string;
    /** Formats y-axis ticks; defaults to plain numbers. */
    axis?: (v: number) => string;
    /** Colour by sign (blue above zero, red below) instead of one colour. */
    diverging?: boolean;
    /** What the bars measure, shown in the tooltip. */
    name: string;
    height?: number;
    ariaLabel: string;
  } = $props();

  const TOP = 14;
  const BOTTOM = 28;
  const LEFT = 52;
  const RIGHT = 12;
  const MAX_BAR = 24;

  let width = $state(0);
  let active = $state<number | null>(null);

  const n = $derived(labels.length);
  const known = $derived(values.filter((v): v is number => v !== null));
  const domain = $derived(niceDomain(known, true));
  const ticks = $derived(
    niceTicks(domain[0], domain[1]).filter((t) => t >= domain[0] && t <= domain[1]),
  );
  const y = $derived(scaleLinear(domain, [height - BOTTOM, TOP]));
  const axisText = $derived(axis ?? axisFormatter(ticks));
  const band = $derived(n === 0 ? 0 : (width - LEFT - RIGHT) / n);
  const barWidth = $derived(Math.max(1, Math.min(MAX_BAR, band - 2)));
  const centres = $derived(labels.map((_, i) => LEFT + band * (i + 0.5)));
  const xTicks = $derived(tickIndices(n, Math.max(2, Math.floor((width - LEFT - RIGHT) / 64))));
  // A value label fits above a bar only when its text is narrower than the slot.
  const showValues = $derived(n <= 6 && known.every((v) => format(v).length * 7 < band));

  function onMove(event: PointerEvent) {
    const box = (event.currentTarget as SVGElement).getBoundingClientRect();
    active = n === 0 ? null : nearestIndex(event.clientX - box.left, centres);
  }

  function onKey(event: KeyboardEvent) {
    if (n === 0) return;
    const cur = active ?? n - 1;
    const next =
      event.key === 'ArrowRight'
        ? Math.min(n - 1, cur + 1)
        : event.key === 'ArrowLeft'
          ? Math.max(0, cur - 1)
          : event.key === 'Home'
            ? 0
            : event.key === 'End'
              ? n - 1
              : event.key === 'Escape'
                ? null
                : undefined;
    if (next === undefined) return;
    event.preventDefault();
    active = next;
  }

  const fill = (v: number): string =>
    diverging ? (v < 0 ? 'var(--neg)' : 'var(--pos)') : 'var(--series-1)';

  const readout = $derived(
    active === null || values[active] === null
      ? ''
      : `${labels[active]}: ${name} ${format(values[active] as number)}`,
  );
</script>

<div class="plot" bind:clientWidth={width}>
  {#if width > 0 && n > 0}
    <svg
      {width}
      {height}
      viewBox="0 0 {width} {height}"
      role="slider"
      aria-valuemin={0}
      aria-valuemax={n - 1}
      aria-valuenow={active ?? n - 1}
      aria-valuetext={active === null ? labels[n - 1] : readout}
      aria-roledescription="bar chart"
      aria-label="{ariaLabel}. Use the left and right arrow keys to read each bar."
      tabindex="0"
      onpointermove={onMove}
      onpointerleave={() => (active = null)}
      onkeydown={onKey}
      onfocus={() => (active ??= n - 1)}
      onblur={() => (active = null)}
    >
      {#each ticks as t (t)}
        <line class="grid" x1={LEFT} x2={width - RIGHT} y1={y(t)} y2={y(t)} />
        <text class="tick" x={LEFT - 8} y={y(t)} dy="0.32em" text-anchor="end">{axisText(t)}</text>
      {/each}
      <line class="axis" x1={LEFT} x2={width - RIGHT} y1={y(0)} y2={y(0)} />
      {#each xTicks as i (i)}
        <text class="tick" x={centres[i]} y={height - BOTTOM + 16} text-anchor="middle">
          {labels[i]}
        </text>
      {/each}

      {#each values as v, i (i)}
        {#if v !== null}
          <path
            class="bar"
            class:dim={active !== null && active !== i}
            d={barPath(centres[i] - barWidth / 2, barWidth, y(0), y(v))}
            style:fill={fill(v)}
          />
          {#if showValues}
            <text
              class="value-label"
              x={centres[i]}
              y={v < 0 ? y(v) + 15 : y(v) - 6}
              text-anchor="middle"
            >
              {format(v)}
            </text>
          {/if}
        {/if}
      {/each}
    </svg>

    {#if active !== null && values[active] !== null}
      <div
        class="tooltip"
        class:flip={centres[active] > width * 0.6}
        style:left="{centres[active]}px"
        style:top="{TOP}px"
        aria-hidden="true"
      >
        <div class="tt-head">{labels[active]}</div>
        <div class="tt-row">
          <span class="tt-key" style:background={fill(values[active] as number)}></span>
          <strong>{format(values[active] as number)}</strong>
          <span class="tt-name">{name}</span>
        </div>
      </div>
    {/if}
  {/if}
</div>
