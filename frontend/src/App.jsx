import { useCallback, useEffect, useState } from "react";
import { USE_MOCKS, createPlan, getPlan } from "./lib/api";
import InvoiceInput from "./components/InvoiceInput";
import NetworkGraph from "./components/NetworkGraph";
import SettlementPanel from "./components/SettlementPanel";
import SolRate from "./components/SolRate";
import { fetchSolUsd } from "./lib/solRate";

export default function App() {
  const [plan, setPlan] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  // Indicative SOL/USD rate for the "≈ SOL" figures (display only).
  const [rate, setRate] = useState(null);
  const [rateLoading, setRateLoading] = useState(false);
  const [rateError, setRateError] = useState(null);

  const loadRate = useCallback(async () => {
    setRateLoading(true);
    setRateError(null);
    try {
      setRate(await fetchSolUsd());
    } catch (e) {
      setRateError(e.message);
    } finally {
      setRateLoading(false);
    }
  }, []);

  // Load the rate once when the page opens.
  useEffect(() => { loadRate(); }, [loadRate]);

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

  // While transfers are being confirmed on devnet, re-check the plan every 2 seconds.
  useEffect(() => {
    if (plan?.status !== "settling") return;
    const t = setTimeout(async () => {
      try {
        setPlan(await getPlan(plan.id));
      } catch (e) {
        setError(e.message);
      }
    }, 2000);
    return () => clearTimeout(t);
  }, [plan]);

  const rateBox = (
    <SolRate
      rate={rate}
      loading={rateLoading}
      error={rateError}
      onRefresh={loadRate}
      onManual={(usdPerSol) => setRate({ usdPerSol, source: "Entered manually", at: new Date() })}
    />
  );

  return (
    <div className="app">
      <header className="topbar">
        <div>
          <h1 className="gradient-text">NetFlow</h1>
          <p className="muted">The fastest payment is the one you no longer need to make.</p>
        </div>
        {USE_MOCKS && <span className="pill pill-mock">MOCK MODE: fixed example plan, no on-chain transfers</span>}
      </header>

      <InvoiceInput onRun={handleRun} busy={busy} rateBox={rateBox} usdPerSol={rate?.usdPerSol} />
      {error && <div className="error">{error}</div>}

      {plan && (
        <>
          <NetworkGraph plan={plan} usdPerSol={rate?.usdPerSol} />
          <SettlementPanel key={plan.id} plan={plan} onPlanUpdate={setPlan} />
        </>
      )}
    </div>
  );
}