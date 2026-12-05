import React, { useState } from 'react';
import { createRoot } from 'react-dom/client';

// Synthetic example sets (integer USD cents). All maths happens in the backend.
const EXAMPLES = {
  devnet: {
    label: 'Small devnet demo ($25 → settles on-chain)',
    invoices: [
      { invoice_id: 'devnet-1', debtor_id: 'A', creditor_id: 'B', amount_minor: 1000 },
      { invoice_id: 'devnet-2', debtor_id: 'B', creditor_id: 'C', amount_minor: 800 },
      { invoice_id: 'devnet-3', debtor_id: 'C', creditor_id: 'A', amount_minor: 700 },
    ],
  },
  headline: {
    label: 'Headline cycle ($25,000; numbers only)',
    invoices: [
      { invoice_id: 'cycle-1', debtor_id: 'A', creditor_id: 'B', amount_minor: 1000000 },
      { invoice_id: 'cycle-2', debtor_id: 'B', creditor_id: 'C', amount_minor: 800000 },
      { invoice_id: 'cycle-3', debtor_id: 'C', creditor_id: 'A', amount_minor: 700000 },
    ],
  },
  offset: {
    label: 'Fully offset cycle (no payment needed)',
    invoices: [
      { invoice_id: 'offset-1', debtor_id: 'A', creditor_id: 'B', amount_minor: 10000 },
      { invoice_id: 'offset-2', debtor_id: 'B', creditor_id: 'C', amount_minor: 10000 },
      { invoice_id: 'offset-3', debtor_id: 'C', creditor_id: 'A', amount_minor: 10000 },
    ],
  },
  invalid: {
    label: 'Invalid input (duplicate invoice ID)',
    invoices: [
      { invoice_id: 'dup-1', debtor_id: 'A', creditor_id: 'B', amount_minor: 1000 },
      { invoice_id: 'dup-1', debtor_id: 'B', creditor_id: 'C', amount_minor: 800 },
    ],
  },
};

const NAMES = { A: 'Company A', B: 'Company B', C: 'Company C', D: 'Company D' };

// Display-only formatting of integer cents (no floating-point money maths).
function usd(cents) {
  if (cents === null || cents === undefined) return '—';
  const sign = cents < 0 ? '−' : '';
  const abs = Math.abs(cents);
  const dollars = Math.floor(abs / 100).toLocaleString('en-US');
  return `${sign}$${dollars}.${String(abs % 100).padStart(2, '0')}`;
}

function apiError(body, fallback) {
  const d = body && body.detail;
  if (!d) return fallback;
  if (typeof d === 'string') return d;
  if (Array.isArray(d)) return d.map((e) => { const where = (e.loc || []).slice(1).join('.'); return (where ? `${where}: ` : '') + String(e.msg).replace(/^Value error, /, ''); }).join('; ');
  return JSON.stringify(d);
}

async function api(path, options = {}) {
  const response = await fetch(`/api${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
  });
  let body = null;
  try { body = await response.json(); } catch { body = null; }
  if (!response.ok) throw new Error(`${response.status}: ${apiError(body, response.statusText)}`);
  return body;
}

function parseCsv(text) {
  const lines = text.trim().split(/\r?\n/).filter(Boolean);
  const header = lines.shift().split(',').map((h) => h.trim());
  const need = ['invoice_id', 'debtor_id', 'creditor_id', 'amount_minor'];
  if (need.some((k) => !header.includes(k))) throw new Error(`CSV header must contain ${need.join(',')}`);
  return lines.map((line, n) => {
    const cells = line.split(',').map((c) => c.trim());
    const row = Object.fromEntries(header.map((h, i) => [h, cells[i]]));
    if (!/^-?\d+$/.test(row.amount_minor)) throw new Error(`row ${n + 2}: amount_minor must be an integer number of cents`);
    return { invoice_id: row.invoice_id, debtor_id: row.debtor_id, creditor_id: row.creditor_id, amount_minor: Number(row.amount_minor) };
  });
}

function App() {
  const [invoices, setInvoices] = useState(EXAMPLES.devnet.invoices);
  const [plan, setPlan] = useState(null);
  const [view, setView] = useState('after');
  const [consent, setConsent] = useState({});
  const [confirmed, setConfirmed] = useState(false);
  const [settleKey, setSettleKey] = useState(null);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');

  const ids = [...new Set(invoices.flatMap((i) => [i.debtor_id, i.creditor_id]).filter(Boolean))].sort();

  function load(name) {
    setInvoices(EXAMPLES[name].invoices.map((i) => ({ ...i })));
    reset();
  }
  function reset() {
    setPlan(null); setConsent({}); setConfirmed(false); setSettleKey(null); setError('');
  }
  function edit(index, field, value) {
    setInvoices((rows) => rows.map((r, i) => (i === index ? { ...r, [field]: field === 'amount_minor' ? (value === '' ? '' : Number(value)) : value.trim() } : r)));
    reset();
  }
  async function importCsv(event) {
    const file = event.target.files[0];
    if (!file) return;
    try { setInvoices(parseCsv(await file.text())); reset(); } catch (e) { setError(e.message); }
    event.target.value = '';
  }

  async function run(label, fn) {
    setBusy(label); setError('');
    try { await fn(); } catch (e) { setError(e.message); } finally { setBusy(''); }
  }

  const createPlan = () => run('Calculating…', async () => {
    const participants = ids.map((id) => ({ id, name: NAMES[id] || `Company ${id}` }));
    const created = await api('/plans', { method: 'POST', body: JSON.stringify({ participants, invoices, currency: 'USD' }) });
    setPlan(created); setView('after'); setConsent({}); setConfirmed(false); setSettleKey(null);
  });

  const involved = plan ? [...new Set(plan.invoices.flatMap((i) => [i.debtor_id, i.creditor_id]))].sort() : [];
  const allConsented = involved.length > 0 && involved.every((p) => consent[p]) && confirmed;

  const approve = () => run('Approving…', async () => {
    const body = { consenting_participant_ids: involved.filter((p) => consent[p]), confirm: true, plan_hash: plan.content_hash };
    setPlan(await api(`/plans/${plan.id}/approve`, { method: 'POST', body: JSON.stringify(body) }));
  });

  const settle = () => run('Settling on Solana devnet…', async () => {
    // One key per plan: a retry of the same click reuses it, so it can never pay twice.
    const key = settleKey || crypto.randomUUID();
    setSettleKey(key);
    try {
      setPlan(await api(`/plans/${plan.id}/settle`, { method: 'POST', headers: { 'Idempotency-Key': key } }));
    } finally {
      try { setPlan(await api(`/plans/${plan.id}`)); } catch { /* keep last known */ }
    }
  });

  // Deliberate second attempt with a NEW key: the backend must refuse (HTTP 409), proving no double payment.
  const duplicateAttempt = () => run('Checking…', async () => {
    await api(`/plans/${plan.id}/settle`, { method: 'POST', headers: { 'Idempotency-Key': crypto.randomUUID() } });
    setPlan(await api(`/plans/${plan.id}`));
  });

  const reconcile = () => run('Checking chain…', async () => {
    setPlan(await api(`/plans/${plan.id}/reconcile`, { method: 'POST' }));
  });

  return (
    <main className="shell">
      <header>
        <p className="eyebrow">NETFLOW · SOLANA DEVNET DEMO · SYNTHETIC DATA</p>
        <h1>The fastest payment is the one you no longer need to make.</h1>
        <p className="lede">Net a consenting group's invoices, approve the exact plan, then settle only what's left as SPL token transfers on Solana devnet.</p>
      </header>

      <section className="card">
        <div className="row between">
          <h2>1 · Invoices <small>(integer USD cents)</small></h2>
          <div className="row">
            {Object.entries(EXAMPLES).map(([k, ex]) => (
              <button key={k} className="ghost" onClick={() => load(k)}>{ex.label}</button>
            ))}
          </div>
        </div>
        <table>
          <thead><tr><th>Invoice</th><th>Debtor</th><th>Creditor</th><th>Amount (cents)</th><th>= USD</th><th /></tr></thead>
          <tbody>
            {invoices.map((inv, i) => (
              <tr key={i}>
                <td><input value={inv.invoice_id} onChange={(e) => edit(i, 'invoice_id', e.target.value)} /></td>
                <td><input className="short" value={inv.debtor_id} onChange={(e) => edit(i, 'debtor_id', e.target.value)} /></td>
                <td><input className="short" value={inv.creditor_id} onChange={(e) => edit(i, 'creditor_id', e.target.value)} /></td>
                <td><input type="number" step="1" value={inv.amount_minor} onChange={(e) => edit(i, 'amount_minor', e.target.value)} /></td>
                <td className="muted">{Number.isInteger(inv.amount_minor) ? usd(inv.amount_minor) : '—'}</td>
                <td><button className="ghost small" onClick={() => { setInvoices(invoices.filter((_, j) => j !== i)); reset(); }}>✕</button></td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="row">
          <button className="ghost" onClick={() => { setInvoices([...invoices, { invoice_id: `inv-${invoices.length + 1}`, debtor_id: '', creditor_id: '', amount_minor: '' }]); reset(); }}>+ Add invoice</button>
          <label className="ghost file">Import CSV<input type="file" accept=".csv,text/csv" onChange={importCsv} /></label>
          <button onClick={createPlan} disabled={!!busy}>{busy === 'Calculating…' ? busy : 'Calculate net plan'}</button>
        </div>
        <p className="muted small">Participants: {ids.map((id) => NAMES[id] || id).join(', ') || '—'}. CSV columns: invoice_id, debtor_id, creditor_id, amount_minor.</p>
      </section>

      {error && <section className="card errorcard"><strong>Rejected:</strong> {error}</section>}

      {plan && (
        <>
          <section className="card">
            <div className="row between">
              <h2>2 · Net plan <small className="muted">#{plan.id.slice(0, 8)} · status <Status s={plan.status} /></small></h2>
              <div className="toggle">
                <button className={view === 'before' ? '' : 'ghost'} onClick={() => setView('before')}>Before: gross invoices</button>
                <button className={view === 'after' ? '' : 'ghost'} onClick={() => setView('after')}>After: net transfers</button>
              </div>
            </div>
            <div className="metrics">
              <Metric label="Gross volume" value={usd(plan.metrics.gross_minor)} sub={`${plan.metrics.gross_count} payments`} />
              <Metric label="Net volume" value={usd(plan.metrics.net_minor)} sub={`${plan.metrics.net_count} payments`} />
              <Metric label="Volume avoided" value={usd(plan.metrics.avoided_minor)} sub="settlement volume, not profit" />
              <Metric label="Reduction" value={plan.metrics.reduction_pct === null ? '—' : `${plan.metrics.reduction_pct}%`} sub="computed by backend" />
            </div>
            <Graph
              nodes={plan.participants.map((p) => p.id)}
              edges={view === 'before'
                ? plan.invoices.map((i) => ({ from: i.debtor_id, to: i.creditor_id, amount: i.amount_minor }))
                : plan.transfers.map((t) => ({ from: t.debtor_id, to: t.creditor_id, amount: t.amount_minor, status: t.status }))}
              tone={view}
            />
            <h3>Net positions (preserved exactly)</h3>
            <div className="metrics">
              {plan.balances.map((b) => (
                <Metric key={b.participant_id} label={NAMES[b.participant_id] || b.participant_id} value={usd(b.amount_minor)} sub={b.amount_minor < 0 ? 'net payer' : b.amount_minor > 0 ? 'net receiver' : 'flat'} />
              ))}
            </div>
          </section>

          <section className="card">
            <h2>3 · Review and consent</h2>
            {plan.transfers.length === 0 ? (
              <p>All obligations cancel out. No payment is needed.</p>
            ) : (
              <table>
                <thead><tr><th>Transfer</th><th>From</th><th>To</th><th>Amount</th><th>Status</th><th>Devnet signature</th></tr></thead>
                <tbody>
                  {plan.transfers.map((t) => (
                    <tr key={t.id}>
                      <td>{t.id}</td>
                      <td>{NAMES[t.debtor_id] || t.debtor_id}</td>
                      <td>{NAMES[t.creditor_id] || t.creditor_id}</td>
                      <td><strong>{usd(t.amount_minor)}</strong></td>
                      <td><Status s={t.status} />{t.error && <div className="muted small">{t.error}</div>}</td>
                      <td className="mono">
                        {t.explorer_url
                          ? <a href={t.explorer_url} target="_blank" rel="noreferrer">{t.signature.slice(0, 10)}…{t.signature.slice(-6)} ↗</a>
                          : t.signature ? <span title="not confirmed: no explorer link shown">{t.signature.slice(0, 10)}… (unconfirmed)</span> : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}

            {plan.status === 'proposed' && (
              <div className="consent">
                <p>Each involved company must consent to <em>this exact plan</em> (hash <span className="mono">{(plan.content_hash || '').slice(0, 12)}…</span>). Any edit creates a new plan.</p>
                <div className="row">
                  {involved.map((p) => (
                    <label key={p} className="check"><input type="checkbox" checked={!!consent[p]} onChange={(e) => setConsent({ ...consent, [p]: e.target.checked })} /> {NAMES[p] || p} approves</label>
                  ))}
                </div>
                <label className="check"><input type="checkbox" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} /> I have reviewed the exact recipients and amounts above.</label>
                <button onClick={approve} disabled={!allConsented || !!busy}>{busy === 'Approving…' ? busy : 'Approve plan'}</button>
                <p className="muted small">Demo consent for controlled devnet wallets, not production identity verification.</p>
              </div>
            )}

            {plan.status === 'approved' && (
              <div className="consent">
                <p>Approved by {plan.approved_participant_ids.join(', ')}. Settling sends {plan.transfers.length} SPL token transfer(s) of the demo token "NetFlow Demo USD" on <strong>Solana devnet</strong>.</p>
                <button onClick={settle} disabled={!!busy}>{busy || 'Settle on Solana devnet'}</button>
              </div>
            )}

            {busy === 'Settling on Solana devnet…' && <p className="note">Signing, broadcasting and waiting for devnet confirmation…</p>}

            {plan.status === 'settling' && (
              <div className="consent">
                <p className="note">A transfer outcome is not yet known. NetFlow never re-sends; it checks the saved signature on chain.</p>
                <button onClick={reconcile} disabled={!!busy}>{busy || 'Reconcile with chain'}</button>
              </div>
            )}

            {plan.status === 'confirmed' && plan.transfers.length > 0 && (
              <p className="ok">✓ All transfers confirmed on Solana devnet. Click a signature to verify it in Solana Explorer.</p>
            )}
            {['partial', 'failed'].includes(plan.status) && <p className="error">Plan {plan.status}: {plan.error}</p>}
            {['confirmed', 'partial', 'failed'].includes(plan.status) && (
              <button className="ghost" onClick={duplicateAttempt} disabled={!!busy}>Try to pay this plan again (duplicate-payment check)</button>
            )}
          </section>
        </>
      )}
      <footer className="muted small">Devnet only · demo token with no monetary value · synthetic invoices · no AI in calculations or signing.</footer>
    </main>
  );
}

function Status({ s }) {
  return <span className={`status s-${s}`}>{s}</span>;
}

function Metric({ label, value, sub }) {
  return <div className="metric"><span>{label}</span><strong>{value}</strong>{sub && <em>{sub}</em>}</div>;
}

function Graph({ nodes, edges, tone }) {
  const W = 640, H = 320, R = 120, cx = W / 2, cy = H / 2 + 6;
  const pos = Object.fromEntries(nodes.map((n, i) => {
    const a = -Math.PI / 2 + (2 * Math.PI * i) / nodes.length;
    return [n, { x: cx + R * 1.6 * Math.cos(a), y: cy + R * Math.sin(a) }];
  }));
  const color = tone === 'before' ? '#f5a97a' : '#74d3ae';
  return (
    <svg className="graph" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${tone} payment network`}>
      <defs>
        <marker id={`arrow-${tone}`} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M0,0 L10,5 L0,10 z" fill={color} />
        </marker>
      </defs>
      {edges.length === 0 && <text x={cx} y={cy - 50} textAnchor="middle" className="glabel">No payments needed</text>}
      {edges.map((e, i) => {
        const a = pos[e.from], b = pos[e.to];
        if (!a || !b) return null;
        const dx = b.x - a.x, dy = b.y - a.y, len = Math.hypot(dx, dy) || 1;
        const ux = dx / len, uy = dy / len, r = 30;
        const sx = a.x + ux * r, sy = a.y + uy * r, ex = b.x - ux * (r + 4), ey = b.y - uy * (r + 4);
        const mx = (sx + ex) / 2 - uy * 28, my = (sy + ey) / 2 + ux * 28;
        return (
          <g key={i}>
            <path d={`M${sx},${sy} Q${mx},${my} ${ex},${ey}`} fill="none" stroke={color} strokeWidth="3" markerEnd={`url(#arrow-${tone})`} opacity={e.status === 'failed' ? 0.35 : 1} />
            <text x={mx} y={my} textAnchor="middle" className="glabel">{usd(e.amount)}{e.status && e.status !== 'pending' ? ` · ${e.status}` : ''}</text>
          </g>
        );
      })}
      {nodes.map((n) => (
        <g key={n}>
          <circle cx={pos[n].x} cy={pos[n].y} r="28" className="node" />
          <text x={pos[n].x} y={pos[n].y + 6} textAnchor="middle" className="nlabel">{n}</text>
        </g>
      ))}
    </svg>
  );
}

createRoot(document.getElementById('root')).render(<App />);
