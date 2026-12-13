/** Format cents as yuan string with 2 decimal places. No float accumulation. */
export function centsToYuan(cents: number): string {
  const isNegative = cents < 0;
  const abs = Math.abs(cents);
  const yuan = Math.floor(abs / 100);
  const fen = abs % 100;
  return `${isNegative ? '-' : ''}${yuan}.${String(fen).padStart(2, '0')}`;
}

/**
 * Parse a yuan amount string into integer cents.
 * Accepts only complete numeric strings with at most 2 decimal places
 * (e.g. "12", "12.3", "12.34"). Returns null for anything else such as
 * "12abc", "19.999", "-1", "1.2.3", or "". Parsed as integers, never via
 * float multiplication, so no rounding drift.
 */
export function parseYuanToCents(input: string): number | null {
  const m = /^(\d+)(?:\.(\d{1,2}))?$/.exec(input.trim());
  if (!m || m[1] === undefined) return null;
  const yuan = Number(m[1]);
  const frac = m[2] === undefined ? 0 : Number(m[2].padEnd(2, '0'));
  return yuan * 100 + frac;
}

/**
 * Parse a stock string into a non-negative integer.
 * Accepts only complete digit strings ("0", "42"); rejects "3.9", "-1", "abc", "".
 */
export function parseStock(input: string): number | null {
  const t = input.trim();
  if (!/^\d+$/.test(t)) return null;
  return Number(t);
}
