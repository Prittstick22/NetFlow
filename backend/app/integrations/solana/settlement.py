"""Plan settlement orchestration on top of Sanaya's storage (issue #4, owner Dev).

Sanaya's API layer calls:
    plan = await settle_plan(plan_id, idempotency_key)   # POST /plans/{id}/settle
    plan = await reconcile_plan(plan_id)                 # POST /plans/{id}/reconcile
Errors: SettleConflict -> HTTP 409, SettleInvalid -> HTTP 422, PlanNotFound -> 404.

Duplicate-payment protection:
- the plan moves approved -> settling with an atomic conditional UPDATE, so two concurrent
  or repeated settle calls cannot both execute;
- the Idempotency-Key is recorded; repeating it returns the current plan without executing;
- each signature is journaled (tx_records + transfers.status='submitted') BEFORE broadcast;
- only 'pending' transfers are ever executed; 'submitted'/'unknown' ones are reconciled via
  chain lookup and never re-sent; execution stops at the first 'unknown'.
"""
from __future__ import annotations

from app.database import connection
from app.integrations.solana.adapter import SettlementError, SolanaAdapter
from app.services.plans import get_plan

JOURNAL_SCHEMA = """
CREATE TABLE IF NOT EXISTS tx_records (
    signature               TEXT PRIMARY KEY,
    plan_id                 TEXT NOT NULL,
    transfer_id             TEXT NOT NULL,
    last_valid_block_height INTEGER,
    status                  TEXT NOT NULL,
    error                   TEXT,
    created_at              TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_at              TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS settle_requests (
    idempotency_key TEXT PRIMARY KEY,
    plan_id         TEXT NOT NULL,
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
"""


class SettleConflict(Exception):
    """Invalid state transition or duplicate execution attempt (HTTP 409)."""


class SettleInvalid(Exception):
    """Plan fails independent verification or pre-flight checks (HTTP 422)."""


def ensure_schema() -> None:
    with connection() as db:
        db.executescript(JOURNAL_SCHEMA)


def _adapter_factory():
    return SolanaAdapter()


def verify_plan(plan: dict) -> None:
    """Independent checks before any money moves (does not trust upstream maths)."""
    transfers = plan["transfers"]
    balances = {b["participant_id"]: b["amount_minor"] for b in plan["balances"]}
    if sum(balances.values()) != 0:
        raise SettleInvalid("plan balances do not sum to zero")
    from_invoices: dict[str, int] = {}
    for inv in plan["invoices"]:
        from_invoices[inv["debtor_id"]] = from_invoices.get(inv["debtor_id"], 0) - inv["amount_minor"]
        from_invoices[inv["creditor_id"]] = from_invoices.get(inv["creditor_id"], 0) + inv["amount_minor"]
    from_transfers: dict[str, int] = {}
    for t in transfers:
        amt = t["amount_minor"]
        if type(amt) is not int or amt <= 0 or t["debtor_id"] == t["creditor_id"]:
            raise SettleInvalid(f"invalid transfer {t['id']}")
        from_transfers[t["debtor_id"]] = from_transfers.get(t["debtor_id"], 0) - amt
        from_transfers[t["creditor_id"]] = from_transfers.get(t["creditor_id"], 0) + amt
    nz = lambda d: {k: v for k, v in d.items() if v != 0}
    if nz(from_invoices) != nz(balances) or nz(from_transfers) != nz(balances):
        raise SettleInvalid("transfers do not preserve every participant's net position")
    involved = {p for t in transfers for p in (t["debtor_id"], t["creditor_id"])}
    involved |= {p for i in plan["invoices"] for p in (i["debtor_id"], i["creditor_id"])}
    missing = involved - set(plan.get("approved_participant_ids", []))
    if missing:
        raise SettleConflict(f"missing consent from {sorted(missing)}")


def _plan_status(statuses: list[str]) -> str:
    if any(s in ("submitted", "unknown", "pending") for s in statuses):
        return "settling" if any(s in ("submitted", "unknown") for s in statuses) else "partial"
    if statuses and all(s == "confirmed" for s in statuses):
        return "confirmed"
    return "partial" if "confirmed" in statuses else "failed"


def _refresh_plan_status(plan_id: str) -> None:
    with connection() as db:
        rows = db.execute("SELECT status FROM transfers WHERE plan_id = ?", (plan_id,)).fetchall()
        statuses = [r["status"] for r in rows]
        status = "confirmed" if not statuses else _plan_status(statuses)
        db.execute("UPDATE plans SET status = ? WHERE id = ?", (status, plan_id))


def _journal(plan_id: str):
    def write(transfer_id: str, signature: str, last_valid_block_height: int) -> None:
        with connection() as db:
            db.execute(
                "INSERT INTO tx_records (signature, plan_id, transfer_id, last_valid_block_height, status)"
                " VALUES (?, ?, ?, ?, 'submitted')",
                (signature, plan_id, transfer_id, last_valid_block_height),
            )
            cur = db.execute(
                "UPDATE transfers SET status = 'submitted', signature = ?"
                " WHERE plan_id = ? AND id = ? AND status = 'pending'",
                (signature, plan_id, transfer_id),
            )
            if cur.rowcount != 1:
                raise SettleConflict(f"transfer {transfer_id} is no longer pending; refusing to send")
    return write


def _record_result(plan_id: str, transfer_id: str, signature: str | None, status: str, error: str | None):
    with connection() as db:
        if signature:
            db.execute(
                "UPDATE tx_records SET status = ?, error = ?,"
                " updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE signature = ?",
                (status, error, signature),
            )
        db.execute(
            "UPDATE transfers SET status = ? WHERE plan_id = ? AND id = ?",
            (status, plan_id, transfer_id),
        )


def _claim(plan_id: str, idempotency_key: str) -> bool:
    """Returns True if this call owns execution; False if it's a repeat of a known key."""
    if not idempotency_key or len(idempotency_key) > 200:
        raise SettleInvalid("Idempotency-Key header is required")
    with connection() as db:
        prior = db.execute(
            "SELECT plan_id FROM settle_requests WHERE idempotency_key = ?", (idempotency_key,)
        ).fetchone()
        if prior is not None:
            if prior["plan_id"] != plan_id:
                raise SettleConflict("Idempotency-Key already used for a different plan")
            return False
        cur = db.execute(
            "UPDATE plans SET status = 'settling' WHERE id = ? AND status = 'approved'", (plan_id,)
        )
        if cur.rowcount != 1:
            raise SettleConflict("plan is not in 'approved' state; settlement already started or not approved")
        db.execute(
            "INSERT INTO settle_requests (idempotency_key, plan_id) VALUES (?, ?)", (idempotency_key, plan_id)
        )
    return True


def _release(plan_id: str, idempotency_key: str) -> None:
    """Pre-flight failed before anything was signed: return the plan to 'approved'
    and free the key so the same request can be retried after fixing the cause."""
    with connection() as db:
        db.execute("UPDATE plans SET status = 'approved' WHERE id = ? AND status = 'settling'", (plan_id,))
        db.execute("DELETE FROM settle_requests WHERE idempotency_key = ?", (idempotency_key,))


async def settle_plan(plan_id: str, idempotency_key: str, adapter=None) -> dict:
    ensure_schema()
    plan = get_plan(plan_id)  # raises PlanNotFound
    if plan["status"] == "approved":
        verify_plan(plan)
    if not _claim(plan_id, idempotency_key):
        return get_plan(plan_id)

    pending = [t for t in plan["transfers"] if t["status"] == "pending"]
    own_adapter = adapter is None
    adapter = adapter or _adapter_factory()
    try:
        await adapter.preflight(pending)
    except SettlementError as exc:
        if own_adapter:
            await adapter.close()
        _release(plan_id, idempotency_key)
        raise SettleInvalid(f"pre-flight failed, nothing sent: {exc}") from exc
    except BaseException:
        if own_adapter:
            await adapter.close()
        _release(plan_id, idempotency_key)
        raise
    try:
        for t in pending:
            try:
                r = await adapter.execute_transfer(t, _journal(plan_id))
            except SettlementError as exc:
                _record_result(plan_id, t["id"], None, "failed", str(exc))
                continue
            _record_result(plan_id, t["id"], r["signature"], r["status"], r.get("error"))
            if r["status"] == "unknown":
                break  # reconcile before any further execution
    finally:
        if own_adapter:
            await adapter.close()
        _refresh_plan_status(plan_id)
    return get_plan(plan_id)


async def reconcile_plan(plan_id: str, adapter=None) -> dict:
    """Chain lookup for submitted/unknown transfers. Never re-sends anything."""
    ensure_schema()
    get_plan(plan_id)
    with connection() as db:
        rows = db.execute(
            "SELECT t.id, t.signature, r.last_valid_block_height FROM transfers t"
            " LEFT JOIN tx_records r ON r.signature = t.signature"
            " WHERE t.plan_id = ? AND t.status IN ('submitted','unknown')",
            (plan_id,),
        ).fetchall()
    if rows:
        own_adapter = adapter is None
        adapter = adapter or _adapter_factory()
        try:
            for row in rows:
                outcome = await adapter.reconcile(row["signature"], row["last_valid_block_height"])
                if outcome == "expired":
                    _record_result(plan_id, row["id"], row["signature"], "failed",
                                   "blockhash expired without landing; never executed")
                elif outcome in ("confirmed", "failed"):
                    _record_result(plan_id, row["id"], row["signature"], outcome, None)
        finally:
            if own_adapter:
                await adapter.close()
    _refresh_plan_status(plan_id)
    return get_plan(plan_id)


def settlement_records(plan_id: str) -> list[dict]:
    """Journal rows for UI/reporting (signatures, statuses, explorer links)."""
    from app.integrations.solana.adapter import explorer_url

    ensure_schema()
    with connection() as db:
        rows = db.execute(
            "SELECT transfer_id, signature, status, error, created_at, updated_at FROM tx_records"
            " WHERE plan_id = ? ORDER BY created_at", (plan_id,),
        ).fetchall()
    return [
        {**dict(r), "explorer_url": explorer_url(r["signature"]) if r["status"] == "confirmed" else None}
        for r in rows
    ]
