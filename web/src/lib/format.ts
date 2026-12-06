const euro = new Intl.NumberFormat('es-ES', {
  style: 'currency',
  currency: 'EUR',
  useGrouping: 'always',
});

/** Format a decimal string from the API (kept as text to preserve precision) as euros. */
export function formatEuro(value: string): string {
  return euro.format(Number(value));
}

const percent = new Intl.NumberFormat('es-ES', {
  style: 'percent',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

/** Format a ratio string from the API (0.0545 -> 5,45 %); null becomes an em dash. */
export function formatPercent(value: string | null): string {
  return value === null ? '—' : percent.format(Number(value));
}

/** True for a strictly negative decimal string. */
export const isNegative = (value: string | null): boolean => value !== null && Number(value) < 0;
