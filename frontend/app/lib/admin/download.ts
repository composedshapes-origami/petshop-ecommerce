/** Save an export (D24). Same name pattern the server sends: `<section>-YYYYMMDD-HHmm-WIB.xlsx`. */
export async function downloadBlob(call: () => Promise<Blob>, section: string): Promise<void> {
  const blob = await call();
  const stamp = new Intl.DateTimeFormat("sv-SE", {
    timeZone: "Asia/Jakarta",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  })
    .format(new Date())
    .replace(/[-:]/g, "")
    .replace(" ", "-");
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${section}-${stamp}-WIB.xlsx`;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
