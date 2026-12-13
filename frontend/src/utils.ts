/** Format cents as yuan string with 2 decimal places. No float accumulation. */
export function centsToYuan(cents: number): string {
  const isNegative = cents < 0;
  const abs = Math.abs(cents);
  const yuan = Math.floor(abs / 100);
  const fen = abs % 100;
  return `${isNegative ? '-' : ''}${yuan}.${String(fen).padStart(2, '0')}`;
}
