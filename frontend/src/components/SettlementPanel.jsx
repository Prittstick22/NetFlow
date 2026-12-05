import { useMemo, useRef, useState } from "react";
import { approvePlan, reconcilePlan, settlePlan } from "../lib/api";
import { formatMoney } from "../lib/money";

const PILL = { confirmed: "pill-confirmed", submitted: "pill-submitted", pending: "pill-pending", failed: "pill-failed", unknown: "pill-pending" };

export default function SettlementPanel({ plan, onPlanUpdate }) {
  const names = Object.fromEntries(plan.participants.map((p) => [p.id, p.name ?? p.id]));
  const involved = useMemo(
    () => [...new Set(plan.invoices.flatMap((i) => [i.debtor_id, i.creditor_id]))].sort(),
    [plan.invoices]
  );
  const [consent, setConsent] = useState({});
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const keys = useRef({});

  const allConsented = involved.length > 0 && involved.every((id) => consent[id]) && confirmed;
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

  const handleApprove = () => run(() => approvePlan(
    plan.id,
    involved.filter((id) => consent[id]),
    plan.content_hash
  ));

  const handleSettle = () => {
    keys.current[plan.id] ??= crypto.randomUUID();
    run(() => settlePlan(plan.id, keys.current[plan.id]));
  };

  const handleDuplicateAttempt = () => run(() => settlePlan(plan.id, crypto.randomUUID()));
  const handleReconcile = () => run(() => reconcilePlan(plan.id));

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
                {t.status === "confirmed" && t.explorer_url ? (
                  <a href={t.explorer_url} target="_blank" rel="noreferrer" className="mono">View confirmed transaction on Solana Explorer ↗</a>
                ) : (
                  <span className="muted small">No confirmed signature</span>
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
          {plan.status !== "approved" && <span className="muted small">Retry reuses the same request key, so a transfer cannot be sent twice.</span>}
        </div>
      )}

      {(plan.status === "settling" || plan.transfers.some((t) => t.status === "unknown")) && (
        <div className="row" style={{ marginTop: 14 }}>
          <div className="notice">Waiting for devnet confirmation or an unknown settlement result.</div>
          <button className="btn" disabled={busy} onClick={handleReconcile}>{busy ? "Checking…" : "Reconcile"}</button>
        </div>
      )}

      {plan.status === "confirmed" && (
        <div className="row" style={{ marginTop: 14 }}>
          <div className="notice" style={{ color: "var(--sol-green)", borderColor: "rgba(20,241,149,.3)" }}>All transfers confirmed on devnet.</div>
          <button className="btn" disabled={busy} onClick={handleDuplicateAttempt}>Try to pay this plan again</button>
        </div>
      )}

      {plan.error && <div className="error">{plan.error}</div>}
      {error && <div className="error">{error}</div>}
    </section>
  );
}