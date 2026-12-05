// The only file that talks to the backend (docs/API.md v1).
export const USE_MOCKS = false;

async function call(method, path, body, headers = {}) {
  let response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: { ...(body ? { "Content-Type": "application/json" } : {}), ...headers },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("Cannot reach the backend. Is Docker running?");
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = data.detail;
    let message;
    if (typeof detail === "string") {
      message = detail;
    } else if (Array.isArray(detail)) {
      message = detail.map((item) => {
        const loc = (item.loc || []).filter((part) => part !== "body").join(".");
        return loc ? `${loc}: ${item.msg}` : item.msg;
      }).join("; ");
    } else {
      message = "Request failed";
    }
    throw new Error(`${response.status}: ${message || response.statusText}`);
  }
  return data;
}

export async function createPlan(payload) {
  return call("POST", "/plans", payload);
}

export async function getPlan(id) {
  return call("GET", `/plans/${encodeURIComponent(id)}`);
}

export async function approvePlan(id, consentingIds, planHash) {
  return call("POST", `/plans/${encodeURIComponent(id)}/approve`, {
    consenting_participant_ids: consentingIds,
    confirm: true,
    plan_hash: planHash,
  });
}

export async function settlePlan(id, idempotencyKey) {
  return call("POST", `/plans/${encodeURIComponent(id)}/settle`, undefined, {
    "Idempotency-Key": idempotencyKey,
  });
}

export async function reconcilePlan(id) {
  return call("POST", `/plans/${encodeURIComponent(id)}/reconcile`);
}