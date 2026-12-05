import { formatMoney, formatSol } from "../lib/money";

// Every number here comes straight from the API's plan.metrics. Nothing is calculated in the browser.
export default function MetricsBar({ metrics, currency, usdPerSol }) {
  const m = metrics ?? {};
  return (
    <div className="stats">
      <div className="stat">
        <div className="stat-label">Gross volume (before)</div>
        <div className="stat-value">{formatMoney(m.gross_minor, currency)}</div>
        <div className="sol">{formatSol(m.gross_minor, usdPerSol)}</div>
        <div className="muted small">{m.gross_count ?? "n/a"} payments</div>
      </div>
      <div className="stat">
        <div className="stat-label">Net volume (after)</div>
        <div className="stat-value" style={{ color: "var(--sol-green)" }}>{formatMoney(m.net_minor, currency)}</div>
        <div className="sol">{formatSol(m.net_minor, usdPerSol)}</div>
        <div className="muted small">{m.net_count ?? "n/a"} payments</div>
      </div>
      <div className="stat">
        <div className="stat-label">Volume avoided</div>
        <div className="stat-value">{formatMoney(m.avoided_minor, currency)}</div>
        <div className="sol">{formatSol(m.avoided_minor, usdPerSol)}</div>
        <div className="muted small">Not profit or fees saved</div>
      </div>
      <div className="stat">
        <div className="stat-label">Reduction</div>
        <div className="stat-value stat-big gradient-text">{m.reduction_pct == null ? "n/a" : `${m.reduction_pct}%`}</div>
      </div>
    </div>
  );
}