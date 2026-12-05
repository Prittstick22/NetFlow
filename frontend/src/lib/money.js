// Money helpers. The API uses integer cents (amount_minor). These only convert and format;
// they never calculate netting results (that is the backend's job).

// "10,000.50" -> 1000050. Returns null if not a valid positive amount with max 2 decimals.
export function dollarsToCents(text) {
  const clean = String(text ?? "").trim().replace(/,/g, "").replace(/^\$/, "");
  const m = clean.match(/^(\d+)(?:\.(\d{1,2}))?$/);
  if (!m) return null;
  const cents = Number(m[1]) * 100 + Number((m[2] ?? "").padEnd(2, "0"));
  return Number.isSafeInteger(cents) && cents > 0 ? cents : null;
}

// 1000050 -> "10000.50" (plain, for input boxes)
export function centsToPlain(cents) {
  const abs = Math.abs(cents);
  return `${cents < 0 ? "-" : ""}${Math.floor(abs / 100)}.${String(abs % 100).padStart(2, "0")}`;
}

// 1000050 -> "$10,000.50" (for display)
export function formatMoney(cents, currency = "USD") {
  if (cents === null || cents === undefined) return "n/a";
  return new Intl.NumberFormat("en-US", { style: "currency", currency }).format(cents / 100);
}


// Indicative only: converts USD cents to SOL at the given rate, for display.
export function formatSol(cents, usdPerSol) {
  if (cents === null || cents === undefined || !(usdPerSol > 0)) return "n/a";
  const sol = cents / 100 / usdPerSol;
  return `≈ ${sol.toLocaleString("en-GB", { maximumFractionDigits: 4 })} SOL`;
}