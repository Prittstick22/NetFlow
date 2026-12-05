import { useMemo, useRef, useState } from "react";
import { approvePlan, explorerUrl, settlePlan } from "../lib/api";
import { formatMoney } from "../lib/money";

const PILL = { confirmed: "pill-confirmed", submitted: "pill-submitted", pending: "pill-pending", failed: "pill-failed", unknown: "pill-pending" };

export default function SettlementPanel({ plan, onPlanUpdate }) {
  const names = Object.fromEntries(plan.participants.map((p) => [p.id, p.name ?? p.id]));
  // Only businesses involved in a transfer need to consent.
  const involved = useMemo(
    () => [...new Set(plan.transfers.flatMap((t) => [t.debtor_id, t.creditor_id]))].sort(),
    [plan.transfers]
  );
  const [consent, setConsent] = useState({});
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  // One key per plan, reused on retry, so the backend can refuse to pay twice.
  const keys = useRef({});

  const allConsented = involved.every((id) => consent[id]) && confirmed;
  const locked = plan.status !== "proposed";

  async function run(fn) {
    setBusy(true);
    setError(null);
    try {
      onPlanUpdate(await fn());
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  const handleApprove = () => run(() => approvePlan(plan.id, involved.filter((id) => consent[id])));
  const handleSettle = () => {
    keys.current[plan.id] ??= crypto.randomUUID();
    run(() => settlePlan(plan.id, keys.current[plan.id]));
  };

  return (
    <section className="card">
      <div className="row spread">
        <h2>3. Approve and settle on Solana devnet</h2>
        <span className="pill pill-neutral">Plan: {plan.status}</span>
      </div>

      <table>
        <thead><tr><th>From</th><th>To</th><th>Amount</th><th>Status</th><th>Transaction</th></tr></thead>
        <tbody>
          {plan.transfers.map((t) => (
            <tr key={t.id}>
              <td>{names[t.debtor_id]}</td>
              <td>{names[t.creditor_id]}</td>
              <td>{formatMoney(t.amount_minor, plan.currency)}</td>
              <td><span className={`pill ${PILL[t.status] ?? "pill-neutral"}`}>{t.status}</span></td>
              <td>
                {t.signature ? (
                  <a href={explorerUrl(t.signature)} target="_blank" rel="noreferrer" className="mono">
                    View on Solana Explorer ↗
                  </a>
                ) : (
                  <span className="muted small">No signature yet</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {plan.status === "proposed" && (
        <div style={{ marginTop: 14 }}>
          <p className="muted small">Every business involved must consent to this exact plan. Editing invoices creates a new plan.</p>
          <div className="row">
            {involved.map((id) => (
              <label key={id} className="row small" style={{ gap: 6 }}>
                <input type="checkbox" checked={!!consent[id]} disabled={busy}
                  onChange={(e) => setConsent((c) => ({ ...c, [id]: e.target.checked }))} />
                {names[id]} consents
              </label>
            ))}
          </div>
          <label className="row small" style={{ gap: 6, marginTop: 8 }}>
            <input type="checkbox" checked={confirmed} disabled={busy} onChange={(e) => setConfirmed(e.target.checked)} />
            I confirm the transfers and amounts above are exactly what will be sent
          </label>
          <button className="btn btn-primary" style={{ marginTop: 12 }} disabled={!allConsented || busy || locked} onClick={handleApprove}>
            {busy ? "Approving…" : "Approve plan"}
          </button>
        </div>
      )}

      {(plan.status === "approved" || plan.status === "failed" || plan.status === "partial") && (
        <div className="row" style={{ marginTop: 14 }}>
          <button className="btn btn-primary" disabled={busy} onClick={handleSettle}>
            {busy ? "Submitting…" : plan.status === "approved" ? "Settle on devnet" : "Retry settlement"}
          </button>
          {plan.status !== "approved" && <span className="muted small">Retry reuses the same request key, so a transfer can't be sent twice.</span>}
        </div>
      )}

      {plan.status === "settling" && <div className="notice">Waiting for devnet confirmation… this updates automatically.</div>}
      {plan.status === "confirmed" && <div className="notice" style={{ color: "var(--sol-green)", borderColor: "rgba(20,241,149,.3)" }}>All transfers confirmed on devnet.</div>}
      {plan.error && <div className="error">{plan.error}</div>}
      {error && <div className="error">{error}</div>}
    </section>
  );
}