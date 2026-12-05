import { useState } from "react";
import { USE_MOCKS, createPlan } from "./lib/api";
import InvoiceInput from "./components/InvoiceInput";
import NetworkGraph from "./components/NetworkGraph";
import SettlementPanel from "./components/SettlementPanel";

export default function App() {
  const [plan, setPlan] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function handleRun(payload) {
    setBusy(true);
    setError(null);
    try {
      setPlan(await createPlan(payload));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="app">
      <header className="topbar">
        <div>
          <h1 className="gradient-text">NetFlow</h1>
          <p className="muted">The fastest payment is the one you no longer need to make.</p>
        </div>
        {USE_MOCKS && <span className="pill pill-mock">MOCK MODE: fixed example plan, no on-chain transfers</span>}
      </header>

      <InvoiceInput onRun={handleRun} busy={busy} />
      {error && <div className="error"><strong>Rejected:</strong> {error}</div>}

      {plan && (
        <>
          <NetworkGraph plan={plan} />
          <SettlementPanel key={plan.id} plan={plan} onPlanUpdate={setPlan} />
        </>
      )}
    </div>
  );
}