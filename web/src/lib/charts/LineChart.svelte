<script lang="ts">
  import {
    axisFormatter,
    endLabelWidth,
    labelsCollide,
    nearestIndex,
    niceDomain,
    niceTicks,
    scaleLinear,
    tickIndices,
  } from './scale';
  import type { Series } from './series';

  let {
    labels,
    series,
    format,
    area = false,
    includeZero = false,
    height = 260,
    ariaLabel,
  }: {
    labels: string[];
    series: Series[];
    /** Formats a value for the tooltip and the end label. */
    format: (v: number) => string;
    /** Soft fill under the line (single series only). Forces a zero baseline. */
    area?: boolean;
    includeZero?: boolean;
    height?: number;
    ariaLabel: string;
  } = $props();

  const TOP = 12;
  const BOTTOM = 28;
  const LEFT = 52;

  let width = $state(0);
  let active = $state<number | null>(null);

  const n = $derived(labels.length);
  const values = $derived(series.flatMap((s) => s.values.filter((v): v is number => v !== null)));
  const domain = $derived(niceDomain(values, area || includeZero));
  const ticks = $derived(
    niceTicks(domain[0], domain[1]).filter((t) => t >= domain[0] && t <= domain[1]),
  );
  const y = $derived(scaleLinear(domain, [height - BOTTOM, TOP]));
  const axisText = $derived(axisFormatter(ticks));

  const lastIndex = (s: Series): number => {
    for (let i = s.values.length - 1; i >= 0; i--) if (s.values[i] !== null) return i;
    return -1;
  };
  const endYs = $derived(
    series.map((s) => {
      const i = lastIndex(s);
      return i < 0 ? 0 : y(s.values[i] as number);
    }),
  );
  // End labels only when they do not collide; otherwise the legend and tooltip carry identity.
  const endLabels = $derived(series.length <= 4 && !labelsCollide(endYs));
  const endTexts = $derived(
    series.flatMap((s) => {
      const i = lastIndex(s);
      return i < 0 ? [] : [format(s.values[i] as number)];
    }),
  );
  const right = $derived(endLabels ? endLabelWidth(endTexts) : 20);
  const plotRight = $derived(Math.max(LEFT + 1, width - right));
  const xs = $derived(
    labels.map((_, i) =>
      n <= 1 ? (LEFT + plotRight) / 2 : LEFT + (i / (n - 1)) * (plotRight - LEFT),
    ),
  );
  const xTicks = $derived(tickIndices(n, Math.max(2, Math.floor((plotRight - LEFT) / 70))));

  function path(s: Series): string {
    let d = '';
    let pen = false;
    s.values.forEach((v, i) => {
      if (v === null) {
        pen = false;
        return;
      }
      d += `${pen ? 'L' : 'M'}${xs[i].toFixed(1)},${y(v).toFixed(1)}`;
      pen = true;
    });
    return d;
  }

  function areaPath(s: Series): string {
    const idx = s.values.flatMap((v, i) => (v === null ? [] : [i]));
    if (idx.length < 2) return '';
    const base = y(Math.max(domain[0], Math.min(0, domain[1])));
    const line = idx.map(
      (i, k) => `${k === 0 ? 'M' : 'L'}${xs[i].toFixed(1)},${y(s.values[i] as number).toFixed(1)}`,
    );
    return `${line.join('')}L${xs[idx[idx.length - 1]].toFixed(1)},${base}L${xs[idx[0]].toFixed(1)},${base}Z`;
  }

  function onMove(event: PointerEvent) {
    const box = (event.currentTarget as SVGElement).getBoundingClientRect();
    active = n === 0 ? null : nearestIndex(event.clientX - box.left, xs);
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

  // Put the tooltip where it hides the fewest points: top or bottom of the plot, in the
  // horizontal span it will occupy (it flips to the left of the cursor on the right side).
  const tipLow = $derived.by(() => {
    if (active === null) return false;
    const boxW = 200;
    const boxH = 30 + 18 * series.length;
    const x = xs[active];
    const [from, to] = x > width * 0.6 ? [x - 12 - boxW, x - 12] : [x + 12, x + 12 + boxW];
    const ys = series.flatMap((s) =>
      s.values.flatMap((v, i) => (v !== null && xs[i] >= from && xs[i] <= to ? [y(v)] : [])),
    );
    const hits = (lo: number, hi: number) => ys.filter((v) => v >= lo - 4 && v <= hi + 4).length;
    const bottom = height - BOTTOM - 8;
    return hits(bottom - boxH, bottom) < hits(TOP, TOP + boxH);
  });

  const readout = $derived(
    active === null
      ? ''
      : `${labels[active]}: ` +
          series
            .filter((s) => s.values[active as number] !== null)
            .map((s) => `${s.name} ${format(s.values[active as number] as number)}`)
            .join(', '),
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
      aria-roledescription="line chart"
      aria-label="{ariaLabel}. Use the left and right arrow keys to read each point."
      tabindex="0"
      onpointermove={onMove}
      onpointerleave={() => (active = null)}
      onkeydown={onKey}
      onfocus={() => (active ??= n - 1)}
      onblur={() => (active = null)}
    >
      {#each ticks as t (t)}
        <line class="grid" x1={LEFT} x2={plotRight} y1={y(t)} y2={y(t)} />
        <text class="tick" x={LEFT - 8} y={y(t)} dy="0.32em" text-anchor="end">{axisText(t)}</text>
      {/each}
      <line class="axis" x1={LEFT} x2={plotRight} y1={height - BOTTOM} y2={height - BOTTOM} />
      {#each xTicks as i (i)}
        <text
          class="tick"
          x={xs[i]}
          y={height - BOTTOM + 16}
          text-anchor={i === 0 && n > 2 ? 'start' : i === n - 1 && n > 2 ? 'end' : 'middle'}
        >
          {labels[i]}
        </text>
      {/each}

      {#if area && series[0]}
        <path class="area" d={areaPath(series[0])} style:fill={series[0].color} />
      {/if}
      {#each series as s (s.id)}
        <path class="line" d={path(s)} style:stroke={s.color} />
      {/each}

      {#each series as s, k (s.id)}
        {@const i = lastIndex(s)}
        {#if i >= 0}
          <circle class="dot" cx={xs[i]} cy={y(s.values[i] as number)} r="4" style:fill={s.color} />
          {#if endLabels}
            <text class="end-label" x={xs[i] + 10} y={endYs[k]} dy="0.32em">
              {format(s.values[i] as number)}
            </text>
          {/if}
        {/if}
      {/each}

      {#if active !== null}
        <line class="crosshair" x1={xs[active]} x2={xs[active]} y1={TOP} y2={height - BOTTOM} />
        {#each series as s (s.id)}
          {#if s.values[active] !== null}
            <circle
              class="dot"
              cx={xs[active]}
              cy={y(s.values[active] as number)}
              r="4"
              style:fill={s.color}
            />
          {/if}
        {/each}
      {/if}
    </svg>

    {#if active !== null}
      <div
        class="tooltip"
        class:flip={xs[active] > width * 0.6}
        style:left="{xs[active]}px"
        style:top={tipLow ? undefined : `${TOP}px`}
        style:bottom={tipLow ? `${BOTTOM + 8}px` : undefined}
        aria-hidden="true"
      >
        <div class="tt-head">{labels[active]}</div>
        {#each series as s (s.id)}
          {#if s.values[active] !== null}
            <div class="tt-row">
              <span class="tt-key" style:background={s.color}></span>
              <strong>{format(s.values[active] as number)}</strong>
              <span class="tt-name">{s.name}</span>
            </div>
          {/if}
        {/each}
      </div>
    {/if}
  {/if}
</div>
