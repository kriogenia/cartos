/** Pure helpers for the SVG charts: scales, ticks, number and label formatting, bar shapes. */

export type Domain = [number, number];

/** Round `span / count` up to 1, 2, 2.5, 5 or 10 times a power of ten. */
function niceStep(span: number, count: number): number {
  const raw = span / Math.max(1, count);
  const power = 10 ** Math.floor(Math.log10(raw));
  const fraction = raw / power;
  const nice =
    fraction <= 1 ? 1 : fraction <= 2 ? 2 : fraction <= 2.5 ? 2.5 : fraction <= 5 ? 5 : 10;
  return nice * power;
}

/** Clean tick values covering [min, max]; the first/last ticks may lie slightly outside. */
export function niceTicks(min: number, max: number, count = 5): number[] {
  if (!Number.isFinite(min) || !Number.isFinite(max)) return [];
  if (min === max) {
    const pad = min === 0 ? 1 : Math.abs(min) * 0.1;
    return niceTicks(min - pad, max + pad, count);
  }
  const step = niceStep(max - min, count);
  const first = Math.floor(min / step) * step;
  const ticks: number[] = [];
  for (let v = first; v <= max + step * 1e-9; v += step) {
    ticks.push(Number(v.toFixed(10)));
  }
  if (ticks[ticks.length - 1] < max)
    ticks.push(Number((ticks[ticks.length - 1] + step).toFixed(10)));
  return ticks;
}

/** Domain of the data widened to its tick boundaries; optionally forced to include zero. */
export function niceDomain(values: number[], includeZero: boolean, count = 5): Domain {
  const finite = values.filter(Number.isFinite);
  if (finite.length === 0) return [0, 1];
  let min = Math.min(...finite);
  let max = Math.max(...finite);
  if (includeZero) {
    min = Math.min(min, 0);
    max = Math.max(max, 0);
  }
  const ticks = niceTicks(min, max, count);
  return [ticks[0], ticks[ticks.length - 1]];
}

export function scaleLinear(domain: Domain, range: [number, number]): (v: number) => number {
  const [d0, d1] = domain;
  const [r0, r1] = range;
  const span = d1 - d0 || 1;
  return (v) => r0 + ((v - d0) / span) * (r1 - r0);
}

const compact = new Intl.NumberFormat('es-ES', { notation: 'compact', maximumFractionDigits: 1 });
const percent0 = new Intl.NumberFormat('es-ES', { style: 'percent', maximumFractionDigits: 1 });

/**
 * One style per axis, from its ticks: compact once the axis reaches 10,000, otherwise in full
 * with just enough decimals that no tick is rounded (2.5 must not read as 3).
 */
export function axisFormatter(ticks: number[]): (v: number) => string {
  const reach = Math.max(0, ...ticks.map((v) => Math.abs(v)));
  if (reach >= 10_000) return (v) => compact.format(v);
  const decimals =
    [0, 1, 2].find((d) =>
      ticks.every((t) => Math.abs(t * 10 ** d - Math.round(t * 10 ** d)) < 1e-6),
    ) ?? 2;
  const full = new Intl.NumberFormat('es-ES', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
    useGrouping: 'always',
  });
  return (v) => full.format(v);
}

export const percentAxis = (v: number): string => percent0.format(v);

/** Up to `max` evenly spaced indices out of `n`, always including the first and last. */
export function tickIndices(n: number, max: number): number[] {
  if (n <= 0) return [];
  if (n <= max) return Array.from({ length: n }, (_, i) => i);
  const step = (n - 1) / (max - 1);
  const picked = new Set<number>();
  for (let i = 0; i < max; i++) picked.add(Math.round(i * step));
  return [...picked].sort((a, b) => a - b);
}

/** Index of the position closest to `x`. */
export function nearestIndex(x: number, positions: number[]): number {
  let best = 0;
  for (let i = 1; i < positions.length; i++) {
    if (Math.abs(positions[i] - x) < Math.abs(positions[best] - x)) best = i;
  }
  return best;
}

const MONTHS = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];

/** `2026-03` or `2026-03-31` -> `mar 26`; quarters and years pass through unchanged. */
export function shortMonth(label: string): string {
  const m = /^(\d{4})-(\d{2})(?:-\d{2})?$/.exec(label);
  if (!m) return label;
  return `${MONTHS[Number(m[2]) - 1]} ${m[1].slice(2)}`;
}

/** `2056-08-01` -> `ago 2056`: for dates where the day does not matter. */
export function monthYear(iso: string): string {
  const m = /^(\d{4})-(\d{2})/.exec(iso);
  return m ? `${MONTHS[Number(m[2]) - 1]} ${m[1]}` : iso;
}

/** `2026-12-03` -> `3 dic 2026`. */
export function longDate(iso: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  return m ? `${Number(m[3])} ${MONTHS[Number(m[2]) - 1]} ${m[1]}` : iso;
}

/**
 * Column path anchored on `baseline`, square there and rounded (`radius`) at the data end.
 * Works for bars growing up (value above the baseline) and down.
 */
export function barPath(
  x: number,
  width: number,
  baseline: number,
  end: number,
  radius = 4,
): string {
  const height = Math.abs(end - baseline);
  if (height === 0 || width <= 0) return '';
  const r = Math.min(radius, height, width / 2);
  const left = x;
  const right = x + width;
  if (end < baseline) {
    // up: round the top corners
    return `M${left},${baseline}V${end + r}Q${left},${end} ${left + r},${end}H${right - r}Q${right},${end} ${right},${end + r}V${baseline}Z`;
  }
  // down: round the bottom corners
  return `M${left},${baseline}V${end - r}Q${left},${end} ${left + r},${end}H${right - r}Q${right},${end} ${right},${end - r}V${baseline}Z`;
}

/** Pixels to reserve right of a line chart for its end labels (12px bold text, ~7.4px a char). */
export function endLabelWidth(texts: string[]): number {
  const longest = Math.max(0, ...texts.map((t) => t.length));
  return Math.min(150, Math.max(76, Math.ceil(longest * 7.4) + 16));
}

/** True when any two labels would sit closer than `minGap` pixels vertically. */
export function labelsCollide(ys: number[], minGap = 14): boolean {
  const sorted = [...ys].sort((a, b) => a - b);
  return sorted.some((y, i) => i > 0 && y - sorted[i - 1] < minGap);
}
