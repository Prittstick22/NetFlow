import { useState } from "react";
import { centsToPlain, dollarsToCents } from "../lib/money";

const EXAMPLES = {
  devnet: {
    label: "Small devnet demo ($25)",
    rows: [
      { invoice_id: "devnet-1", debtor_id: "A", creditor_id: "B", amount: "10.00" },
      { invoice_id: "devnet-2", debtor_id: "B", creditor_id: "C", amount: "8.00" },
      { invoice_id: "devnet-3", debtor_id: "C", creditor_id: "A", amount: "7.00" },
    ],
  },
  headline: {
    label: "Headline cycle ($25,000)",
    rows: [
      { invoice_id: "cycle-1", debtor_id: "A", creditor_id: "B", amount: "10000.00" },
      { invoice_id: "cycle-2", debtor_id: "B", creditor_id: "C", amount: "8000.00" },
      { invoice_id: "cycle-3", debtor_id: "C", creditor_id: "A", amount: "7000.00" },
    ],
  },
  invalid: {
    label: "Invalid input (duplicate ID)",
    rows: [
      { invoice_id: "dup-1", debtor_id: "A", creditor_id: "B", amount: "10.00" },
      { invoice_id: "dup-1", debtor_id: "B", creditor_id: "C", amount: "8.00" },
    ],
  },
};

const DEMO_NAMES = { A: "Company A", B: "Company B", C: "Company C", D: "Company D" };
const empty = () => ({ invoice_id: "", debtor_id: "", creditor_id: "", amount: "" });

// Checks each row. Returns a list of human-readable problems (empty list = valid).
function validate(rows) {
  const errors = [];
  if (rows.length === 0) errors.push("Add at least one invoice.");
  const seen = new Set();
  rows.forEach((r, i) => {
    const n = `Row ${i + 1}`;
    if (!r.invoice_id.trim()) errors.push(`${n}: invoice ID is required.`);
    seen.add(r.invoice_id.trim());
    if (!r.debtor_id.trim() || !r.creditor_id.trim()) errors.push(`${n}: debtor and creditor are required.`);
    else if (r.debtor_id.trim() === r.creditor_id.trim()) errors.push(`${n}: a business cannot owe itself.`);
    if (dollarsToCents(r.amount) === null) errors.push(`${n}: amount must be a positive number with up to 2 decimals.`);
  });
  return errors;
}

// Reads a CSV with header invoice_id,debtor_id,creditor_id,amount_minor (docs/API.md).
function parseCsv(text) {
  const lines = text.trim().split(/\r?\n/).filter(Boolean);
  const header = lines.shift()?.split(",").map((h) => h.trim());
  const expected = ["invoice_id", "debtor_id", "creditor_id", "amount_minor"];
  if (!header || expected.some((h, i) => header[i] !== h)) {
    throw new Error(`CSV header must be: ${expected.join(",")}`);
  }
  return lines.map((line, i) => {
    const [invoice_id, debtor_id, creditor_id, amount_minor] = line.split(",").map((c) => c.trim());
    if (!/^\d+$/.test(amount_minor ?? "")) throw new Error(`CSV line ${i + 2}: amount_minor must be whole cents`);
    return { invoice_id, debtor_id, creditor_id, amount: centsToPlain(Number(amount_minor)) };
  });
}

export default function InvoiceInput({ onRun, busy }) {
  const [rows, setRows] = useState(EXAMPLES.devnet.rows);
  const [errors, setErrors] = useState([]);

  const update = (i, field, value) => setRows((rs) => rs.map((r, j) => (j === i ? { ...r, [field]: value } : r)));

  async function handleFile(e) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    try {
      setRows(parseCsv(await file.text()));
      setErrors([]);
    } catch (err) {
      setErrors([err.message]);
    }
  }

  function loadExample(example) {
    setRows(EXAMPLES[example].rows.map((row) => ({ ...row })));
    setErrors([]);
  }

  function handleRun() {
    const problems = validate(rows);
    setErrors(problems);
    if (problems.length) return;
    const ids = [...new Set(rows.flatMap((r) => [r.debtor_id.trim(), r.creditor_id.trim()]))].sort();
    onRun({
      participants: ids.map((id) => ({ id, name: DEMO_NAMES[id] ?? id })),
      invoices: rows.map((r) => ({
        invoice_id: r.invoice_id.trim(),
        debtor_id: r.debtor_id.trim(),
        creditor_id: r.creditor_id.trim(),
        amount_minor: dollarsToCents(r.amount),
      })),
      currency: "USD",
    });
  }

  return (
    <section className="card">
      <div className="row spread">
        <h2>1. Outstanding invoices</h2>
        <div className="row">
          {Object.entries(EXAMPLES).map(([key, example]) => (
            <button key={key} className="btn btn-small" onClick={() => loadExample(key)} disabled={busy}>{example.label}</button>
          ))}
          <label className="btn btn-small">
            Upload CSV
            <input type="file" accept=".csv" onChange={handleFile} hidden />
          </label>
        </div>
      </div>
      <p className="muted small">Synthetic demo invoices. Amounts in USD integer cents. Edit, add or upload a CSV.</p>

      <table>
        <thead><tr><th>Invoice ID</th><th>Debtor (pays)</th><th>Creditor (is owed)</th><th>Amount (USD)</th><th></th></tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              <td><input value={r.invoice_id} onChange={(e) => update(i, "invoice_id", e.target.value)} /></td>
              <td><input value={r.debtor_id} onChange={(e) => update(i, "debtor_id", e.target.value)} /></td>
              <td><input value={r.creditor_id} onChange={(e) => update(i, "creditor_id", e.target.value)} /></td>
              <td><input value={r.amount} className={r.amount && dollarsToCents(r.amount) === null ? "invalid" : ""} onChange={(e) => update(i, "amount", e.target.value)} /></td>
              <td><button className="btn btn-small" onClick={() => setRows((rs) => rs.filter((_, j) => j !== i))} aria-label="Remove row">✕</button></td>
            </tr>
          ))}
        </tbody>
      </table>

      {errors.length > 0 && <div className="error">Please fix:<ul>{errors.map((e) => <li key={e}>{e}</li>)}</ul></div>}

      <div className="row" style={{ marginTop: 12 }}>
        <button className="btn" onClick={() => setRows((rs) => [...rs, empty()])} disabled={busy}>+ Add invoice</button>
        <button className="btn btn-primary" onClick={handleRun} disabled={busy}>{busy ? "Calculating…" : "Calculate net settlement"}</button>
      </div>
    </section>
  );
}