import React, { useState } from 'react';
import { createRoot } from 'react-dom/client';

const initialInvoices = [
  { invoice_id: 'i1', debtor_id: 'A', creditor_id: 'B', amount_minor: 1000 },
  { invoice_id: 'i2', debtor_id: 'B', creditor_id: 'C', amount_minor: 800 },
  { invoice_id: 'i3', debtor_id: 'C', creditor_id: 'A', amount_minor: 700 },
];
const participants = [
  { id: 'A', name: 'Company A' },
  { id: 'B', name: 'Company B' },
  { id: 'C', name: 'Company C' },
];

function App() {
  const [invoices, setInvoices] = useState(JSON.stringify(initialInvoices, null, 2));
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function preview() {
    setLoading(true);
    setError('');
    try {
      const response = await fetch('/api/plans/preview', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ participants, invoices: JSON.parse(invoices), currency: 'USD' }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'Preview failed');
      setResult(body);
    } catch (err) {
      setResult(null);
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="shell">
      <header>
        <p className="eyebrow">NETFLOW · DEVNET DEMO</p>
        <h1>Net obligations, reduced before settlement.</h1>
        <p className="lede">Preview a deterministic netting plan from synthetic USD-cent invoices.</p>
      </header>
      <section className="card">
        <label htmlFor="invoices">Invoices JSON</label>
        <textarea id="invoices" value={invoices} onChange={(event) => setInvoices(event.target.value)} />
        <button onClick={preview} disabled={loading}>{loading ? 'Calculating…' : 'Preview netting plan'}</button>
        {error && <p className="error">{error}</p>}
      </section>
      {result && (
        <section className="card result">
          <div className="metrics">
            <Metric label="Gross cents" value={result.metrics.gross_minor} />
            <Metric label="Net cents" value={result.metrics.net_minor} />
            <Metric label="Avoided cents" value={result.metrics.avoided_minor} />
            <Metric label="Reduction" value={`${result.metrics.reduction_pct ?? '—'}%`} />
          </div>
          <h2>Net balances</h2>
          <pre>{JSON.stringify(result.balances, null, 2)}</pre>
          <h2>Preview transfers</h2>
          <pre>{JSON.stringify(result.transfers, null, 2)}</pre>
          <p className="note">Preview only. No consent, wallet signing, or devnet broadcast has occurred.</p>
        </section>
      )}
    </main>
  );
}

function Metric({ label, value }) {
  return <div className="metric"><span>{label}</span><strong>{value}</strong></div>;
}

createRoot(document.getElementById('root')).render(<App />);
