const grouping = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 0 });

/**
 * The only way to show money (D16): integer rupiah → "Rp 125.000".
 * Uses a plain space (not Intl's NBSP currency output) so text is predictable in
 * tests and emails.
 */
export function formatRupiah(amount: number): string {
  if (!Number.isInteger(amount)) {
    throw new TypeError(`formatRupiah expects integer rupiah, got ${amount}`);
  }
  const sign = amount < 0 ? "-" : "";
  return `${sign}Rp ${grouping.format(Math.abs(amount))}`;
}
