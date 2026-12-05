import { useState } from "react";

// Shows the SOL/USD rate used for the "≈ SOL" figures, where it came from and when.
// The user can refresh it or type their own rate. If nothing is available, it says so.
export default function SolRate({ rate, loading, error, onRefresh, onManual }) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState("");
  const [inputError, setInputError] = useState(null);

  function save() {
    const n = Number(text);
    if (!(n > 0)) return setInputError("Enter a positive number, e.g. 150.25");
    onManual(n);
    setEditing(false);
    setInputError(null);
  }

  return (
    <div className="rate">
      {rate ? (
        <span>
          1 SOL = <strong>${rate.usdPerSol.toLocaleString("en-US", { maximumFractionDigits: 2 })}</strong>
          <span className="muted small"> · {rate.source} · {rate.at.toLocaleTimeString("en-GB")} · indicative only, not used for settlement</span>
        </span>
      ) : (
        <span className="muted small">{loading ? "Loading SOL price…" : `SOL price unavailable${error ? `: ${error}` : ""}`}</span>
      )}

      <div className="row" style={{ gap: 8 }}>
        <button className="btn btn-small" onClick={onRefresh} disabled={loading}>↻ Refresh rate</button>
        {editing ? (
          <>
            <input style={{ width: 110 }} placeholder="USD per SOL" value={text} onChange={(e) => setText(e.target.value)} />
            <button className="btn btn-small" onClick={save}>Use rate</button>
          </>
        ) : (
          <button className="btn btn-small" onClick={() => setEditing(true)}>Set rate manually</button>
        )}
      </div>
      {inputError && <div className="error">{inputError}</div>}
    </div>
  );
}