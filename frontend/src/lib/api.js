// The ONLY file that talks to the backend (docs/API.md v1).
// Change to false when Sanaya's API is live.
export const USE_MOCKS = false;

import fixture from "./fixtures/plan.json";

let mock = null;

async function call(method, path, body, headers = {}) {
  let res;
  try {
    res = await fetch(`/api${path}`, {
      method,
      headers: { ...(body ? { "Content-Type": "application/json" } : {}), ...headers },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("Cannot reach the backend. Is Docker running?");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = data.detail;
    const msg = typeof d === "string" ? d : Array.isArray(d) ? d.map((x) => x.msg).join("; ") : "";
    throw new Error(msg || `Request failed (${res.status})`);
  }
  return data;
}

const pause = (ms) => new Promise((r) => setTimeout(r, ms));
const copy = (x) => structuredClone(x);

export async function createPlan(payload) {
  if (USE_MOCKS) {
    await pause(300);
    // Mock does NOT calculate netting; it always returns the fixed example plan.
    mock = copy(fixture);
    return copy(mock);
  }
  return call("POST", "/plans", payload);
}

export async function getPlan(id) {
  if (USE_MOCKS) {
    await pause(150);
    return copy(mock);
  }
  return call("GET", `/plans/${encodeURIComponent(id)}`);
}

export async function approvePlan(id, consentingIds) {
  if (USE_MOCKS) {
    await pause(300);
    const needed = new Set(mock.transfers.flatMap((t) => [t.debtor_id, t.creditor_id]));
    const missing = [...needed].filter((p) => !consentingIds.includes(p));
    if (missing.length) throw new Error(`Consent missing from: ${missing.join(", ")}`);
    mock.status = "approved";
    return copy(mock);
  }
  return call("POST", `/plans/${encodeURIComponent(id)}/approve`, {
    consenting_participant_ids: consentingIds,
    confirm: true,
  });
}

export async function settlePlan(id, idempotencyKey) {
  if (USE_MOCKS) {
    await pause(300);
    if (mock.status !== "approved" && mock.status !== "failed") throw new Error("Plan must be approved before settlement");
    // Honest mock: no fake signatures. Shows "settling" then a clearly labelled failure.
    mock.status = "settling";
    mock.transfers.forEach((t) => (t.status = "submitted"));
    setTimeout(() => {
      mock.status = "failed";
      mock.transfers.forEach((t) => (t.status = "failed"));
      mock.error = "Mock mode: no on-chain transfer was made.";
    }, 2000);
    return copy(mock);
  }
  return call("POST", `/plans/${encodeURIComponent(id)}/settle`, undefined, { "Idempotency-Key": idempotencyKey });
}

export const explorerUrl = (signature) =>
  `https://explorer.solana.com/tx/${encodeURIComponent(signature)}?cluster=devnet`;