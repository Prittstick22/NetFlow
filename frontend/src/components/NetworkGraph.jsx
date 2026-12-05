import { useMemo, useState } from "react";
import { ReactFlow, Background, MarkerType } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { formatMoney } from "../lib/money";
import MetricsBar from "./MetricsBar";

const PURPLE = "#9945FF";
const GREEN = "#14F195";

// Places businesses evenly around a circle so arrows don't overlap the boxes.
function layout(participants) {
  const r = 150;
  return participants.map((p, i) => {
    const angle = (2 * Math.PI * i) / participants.length - Math.PI / 2;
    return {
      id: p.id,
      position: { x: 250 + r * Math.cos(angle), y: 170 + r * Math.sin(angle) },
      data: { label: p.name ?? p.id },
    };
  });
}

function toEdges(items, idKey, colour, animated, currency) {
  return items.map((x) => ({
    id: String(x[idKey]),
    source: x.debtor_id,
    target: x.creditor_id,
    label: formatMoney(x.amount_minor, currency),
    animated,
    style: { stroke: colour, strokeWidth: 2 },
    markerEnd: { type: MarkerType.ArrowClosed, color: colour },
    labelStyle: { fill: "#F5F5F7", fontWeight: 600 },
    labelBgStyle: { fill: "#15151F" },
    labelBgPadding: [6, 3],
  }));
}

export default function NetworkGraph({ plan, usdPerSol }) {
  const [view, setView] = useState("before");
  const nodes = useMemo(() => layout(plan.participants), [plan.participants]);
  const edges = useMemo(
    () =>
      view === "before"
        ? toEdges(plan.invoices, "invoice_id", PURPLE, false, plan.currency)
        : toEdges(plan.transfers, "id", GREEN, true, plan.currency),
    [view, plan]
  );
  const names = Object.fromEntries(plan.participants.map((p) => [p.id, p.name ?? p.id]));

  return (
    <section className="card">
      <div className="row spread">
        <h2>2. Payment network</h2>
        <div className="toggle" role="tablist">
          <button className={view === "before" ? "active" : ""} onClick={() => setView("before")}>Before: gross invoices</button>
          <button className={view === "after" ? "active" : ""} onClick={() => setView("after")}>After: net transfers</button>
        </div>
      </div>

      <MetricsBar metrics={plan.metrics} currency={plan.currency} usdPerSol={usdPerSol} />

      <div className="graph" style={{ marginTop: 12 }}>
        <ReactFlow key={view} nodes={nodes} edges={edges} fitView nodesConnectable={false} proOptions={{ hideAttribution: true }}>
          <Background color="#2A2A3A" gap={24} />
        </ReactFlow>
      </div>

      <h2 style={{ marginTop: 16 }}>Net positions</h2>
      <p className="muted small">Each business's overall position from the API. Settlement must leave these unchanged.</p>
      <table>
        <thead><tr><th>Business</th><th>Net position</th><th></th></tr></thead>
        <tbody>
          {plan.balances.map((b) => (
            <tr key={b.participant_id}>
              <td>{names[b.participant_id] ?? b.participant_id}</td>
              <td>{formatMoney(b.amount_minor, plan.currency)}</td>
              <td className="muted small">{b.amount_minor < 0 ? "pays" : b.amount_minor > 0 ? "receives" : "even"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}