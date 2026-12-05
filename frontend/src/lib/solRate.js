// Fetches the live SOL price in USD from CoinGecko's public API.
// Used ONLY to show an indicative "≈ SOL" figure. Never used for settlement amounts.
const URL = "https://api.coingecko.com/api/v3/simple/price?ids=solana&vs_currencies=usd&include_last_updated_at=true";

export async function fetchSolUsd() {
  const res = await fetch(URL);
  if (!res.ok) throw new Error(`Price service returned ${res.status}`);
  const data = await res.json();
  const usdPerSol = data?.solana?.usd;
  if (typeof usdPerSol !== "number" || !(usdPerSol > 0)) throw new Error("Price service returned no valid SOL price");
  const ts = data.solana.last_updated_at;
  return { usdPerSol, source: "CoinGecko (live)", at: ts ? new Date(ts * 1000) : new Date() };
}