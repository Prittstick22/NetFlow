"""Approve, settle and reconcile plans (issue #13).

Safety rules (AGENTS.md, docs/API.md, docs/SOLANA.md):
- consent is bound to the plan's content hash; every involved participant must consent;
- only an approved plan settles, once; a second attempt is 409 and an
  Idempotency-Key replay returns the stored result without executing again;
- plan contents are verified independently (conservation) before any signing;
- each signature is journaled (write-once) BEFORE broadcast by Dev's adapter;
- execution stops at the first transfer that is not confirmed; unknown outcomes
  are never re-sent, only reconciled against the chain;
- a transfer is "confirmed" only when the adapter reports chain confirmation.
"""
import json
import sqlite3
from collections import defaultdict
from typing import Callable

from app.database import connection
from app.integrations.solana.adapter import SettlementError, SolanaAdapter
from app.models.settlement import ApproveRequest
from app.services.plans import PlanNotFound, get_plan, plan_hash

AdapterFactory = Callable[[], SolanaAdapter]


class PlanConflict(Exception):
    """Request not allowed in the plan's current state (HTTP 409)."""


class SettlementUnavailable(Exception):
    """Settlement cannot start; nothing was signed or sent (HTTP 503)."""


# ---------------------------------------------------------------- approve

def approve_plan(plan_id: str, request: ApproveRequest) -> dict:
    if request.confirm is not True:
        raise ValueError("confirm must be true to approve a plan")
    consenting = request.consenting_participant_ids
    if len(set(consenting)) != len(consenting):
        raise ValueError("consenting_participant_ids contains duplicates")

    with connection() as db:
        plan = _load(db, plan_id)
        if plan["status"] != "proposed":
            raise PlanConflict(f"plan is {plan['status']}; only a proposed plan can be approved")
        _check_hash(plan)
        if request.plan_hash is not None and request.plan_hash != plan["content_hash"]:
            raise PlanConflict("plan_hash does not match this plan; review the current plan and approve again")

        known = {p["id"] for p in plan["participants"]}
        unknown = [p for p in consenting if p not in known]
        if unknown:
            raise ValueError(f"unknown participants: {unknown}")

        db.executemany(
            "INSERT OR IGNORE INTO approvals (plan_id, participant_id, plan_hash) VALUES (?, ?, ?)",
            [(plan_id, pid, plan["content_hash"]) for pid in consenting],
        )
        approved = {r[0] for r in db.execute("SELECT participant_id FROM approvals WHERE plan_id = ?", (plan_id,))}
        if _involved(plan) <= approved:
            db.execute("UPDATE plans SET status = 'approved' WHERE id = ? AND status = 'proposed'", (plan_id,))
    return get_plan(plan_id)


# ---------------------------------------------------------------- settle

async def settle_plan(plan_id: str, idempotency_key: str, adapter_factory: AdapterFactory) -> dict:
    if not idempotency_key.strip():
        raise ValueError("Idempotency-Key header must not be empty")

    with connection() as db:
        seen = db.execute(
            "SELECT plan_id FROM settle_requests WHERE idempotency_key = ?", (idempotency_key,)
        ).fetchone()
        if seen is not None:
            if seen["plan_id"] != plan_id:
                raise PlanConflict("Idempotency-Key was already used for a different plan")
            return get_plan(plan_id)  # replay: never execute twice

        plan = _load(db, plan_id)
        if plan["status"] != "approved":
            raise PlanConflict(f"plan is {plan['status']}; only an approved plan can be settled, once")
        _check_hash(plan)
        _check_consent(db, plan)
        verify_conservation(plan)

    try:
        adapter = adapter_factory()
    except SettlementError as exc:
        raise SettlementUnavailable(f"Solana settlement not configured, nothing sent: {exc}") from exc

    try:
        _claim(plan_id, idempotency_key)
        transfers = [t for t in plan["transfers"] if t["status"] == "pending"]
        if transfers:
            try:
                await adapter.preflight(transfers)
            except Exception as exc:  # preflight only reads the chain: nothing was sent
                _release(plan_id, idempotency_key, f"preflight failed, nothing sent: {exc}")
                raise SettlementUnavailable(f"settlement preflight failed, nothing sent: {exc}") from exc
            for transfer in transfers:
                if await _execute_one(plan_id, transfer, adapter) != "confirmed":
                    break  # never continue past a failed or unknown transfer
        _finish(plan_id)
    finally:
        await adapter.close()
    return get_plan(plan_id)


async def _execute_one(plan_id: str, transfer: dict, adapter: SolanaAdapter) -> str:
    tid = transfer["id"]

    def journal(transfer_id: str, signature: str, last_valid_block_height: int) -> None:
        # Runs after signing and BEFORE broadcast; if it raises, the adapter sends nothing.
        if transfer_id != tid:
            raise RuntimeError("journal called for unexpected transfer")
        with connection() as db:
            cur = db.execute(
                "UPDATE transfers SET signature = ?, last_valid_block_height = ?, status = 'submitted'"
                " WHERE plan_id = ? AND id = ? AND status = 'pending' AND signature IS NULL",
                (signature, last_valid_block_height, plan_id, tid),
            )
            if cur.rowcount != 1:
                raise RuntimeError(f"transfer {tid} is not pending; refusing to broadcast")

    payload = {k: transfer[k] for k in ("id", "debtor_id", "creditor_id", "amount_minor")}
    try:
        result = await adapter.execute_transfer(payload, journal)
        status, error = result["status"], result.get("error")
        if result.get("signature") and result["signature"] != _signature(plan_id, tid):
            status, error = "unknown", "adapter signature differs from journaled signature; reconcile"
    except Exception as exc:
        # If a signature was journaled the broadcast may have happened: unknown, never failed.
        if _signature(plan_id, tid):
            status, error = "unknown", f"outcome unknown after {type(exc).__name__}; reconcile before any retry"
        else:
            status, error = "failed", f"not sent: {type(exc).__name__}: {exc}"

    if status not in ("confirmed", "failed", "unknown"):
        status, error = "unknown", f"unexpected adapter status {status!r}; reconcile"
    with connection() as db:
        db.execute(
            "UPDATE transfers SET status = ?, error = ? WHERE plan_id = ? AND id = ?",
            (status, error, plan_id, tid),
        )
    return status


# ---------------------------------------------------------------- reconcile

async def reconcile_plan(plan_id: str, adapter_factory: AdapterFactory) -> dict:
    """Look up journaled signatures on chain. Never signs or re-sends anything."""
    with connection() as db:
        plan = _load(db, plan_id)
    if plan["status"] != "settling":
        raise PlanConflict(f"plan is {plan['status']}; only a settling plan needs reconciliation")
    try:
        adapter = adapter_factory()
    except SettlementError as exc:
        raise SettlementUnavailable(f"Solana not configured: {exc}") from exc

    try:
        with connection() as db:
            rows = db.execute(
                "SELECT id, signature, last_valid_block_height FROM transfers"
                " WHERE plan_id = ? AND status IN ('submitted','unknown') AND signature IS NOT NULL",
                (plan_id,),
            ).fetchall()
        for row in rows:
            chain = await adapter.reconcile(row["signature"], row["last_valid_block_height"])
            if chain == "confirmed":
                update = ("confirmed", None)
            elif chain == "failed":
                update = ("failed", "transaction failed on chain")
            elif chain == "expired":
                update = ("failed", "never landed: blockhash expired; a new plan and approval are needed")
            else:
                continue  # still unknown: leave as is, never re-send
            with connection() as db:
                db.execute(
                    "UPDATE transfers SET status = ?, error = ? WHERE plan_id = ? AND id = ?",
                    (*update, plan_id, row["id"]),
                )
        _finish(plan_id)
    finally:
        await adapter.close()
    return get_plan(plan_id)


# ---------------------------------------------------------------- checks

def verify_conservation(plan: dict) -> None:
    """Independent check (no finance engine): stored balances follow from the
    invoices, sum to zero, and executing the transfers yields exactly them."""
    expected: dict[str, int] = defaultdict(int)
    for inv in plan["invoices"]:
        expected[inv["debtor_id"]] -= inv["amount_minor"]
        expected[inv["creditor_id"]] += inv["amount_minor"]
    stored = {b["participant_id"]: b["amount_minor"] for b in plan["balances"]}
    settled: dict[str, int] = defaultdict(int)
    for t in plan["transfers"]:
        amount = t["amount_minor"]
        if type(amount) is not int or amount <= 0 or t["debtor_id"] == t["creditor_id"]:
            raise PlanConflict(f"transfer {t['id']} is invalid; refusing to settle")
        settled[t["debtor_id"]] -= amount
        settled[t["creditor_id"]] += amount

    people = set(expected) | set(stored) | set(settled)
    if sum(stored.values()) != 0:
        raise PlanConflict("stored balances do not sum to zero; refusing to settle")
    for pid in people:
        if not (expected.get(pid, 0) == stored.get(pid, 0) == settled.get(pid, 0)):
            raise PlanConflict(f"balances do not conserve for {pid}; refusing to settle")


def _check_hash(plan: dict) -> None:
    recomputed = plan_hash(plan["currency"], plan["participants"], plan["invoices"], plan["balances"], plan["transfers"])
    if plan["content_hash"] is None or recomputed != plan["content_hash"]:
        raise PlanConflict("plan contents do not match their hash; refusing")


def _check_consent(db: sqlite3.Connection, plan: dict) -> None:
    rows = db.execute("SELECT participant_id, plan_hash FROM approvals WHERE plan_id = ?", (plan["id"],)).fetchall()
    if any(r["plan_hash"] != plan["content_hash"] for r in rows):
        raise PlanConflict("an approval was given for different plan contents; refusing")
    missing = _involved(plan) - {r["participant_id"] for r in rows}
    if missing:
        raise PlanConflict(f"missing consent from {sorted(missing)}")


def _involved(plan: dict) -> set[str]:
    return {p for inv in plan["invoices"] for p in (inv["debtor_id"], inv["creditor_id"])}


# ---------------------------------------------------------------- state

def _load(db: sqlite3.Connection, plan_id: str) -> dict:
    if db.execute("SELECT 1 FROM plans WHERE id = ?", (plan_id,)).fetchone() is None:
        raise PlanNotFound(plan_id)
    return get_plan(plan_id)


def _signature(plan_id: str, tid: str) -> str | None:
    with connection() as db:
        row = db.execute("SELECT signature FROM transfers WHERE plan_id = ? AND id = ?", (plan_id, tid)).fetchone()
    return row["signature"] if row else None


def _claim(plan_id: str, idempotency_key: str) -> None:
    """Atomically record the key and move approved -> settling (only one caller wins)."""
    try:
        with connection() as db:
            db.execute("INSERT INTO settle_requests (idempotency_key, plan_id) VALUES (?, ?)", (idempotency_key, plan_id))
            cur = db.execute(
                "UPDATE plans SET status = 'settling', error = NULL WHERE id = ? AND status = 'approved'", (plan_id,)
            )
            if cur.rowcount != 1:
                raise PlanConflict("plan is no longer approved; settlement already started")
    except sqlite3.IntegrityError as exc:
        raise PlanConflict("Idempotency-Key already used") from exc


def _release(plan_id: str, idempotency_key: str, error: str) -> None:
    """Undo a claim when nothing was signed, so the plan can be settled after fixing the cause."""
    with connection() as db:
        signed = db.execute(
            "SELECT 1 FROM transfers WHERE plan_id = ? AND signature IS NOT NULL", (plan_id,)
        ).fetchone()
        if signed:
            return
        db.execute("DELETE FROM settle_requests WHERE idempotency_key = ?", (idempotency_key,))
        db.execute(
            "UPDATE plans SET status = 'approved', error = ? WHERE id = ? AND status = 'settling'", (error, plan_id)
        )


def _finish(plan_id: str) -> None:
    with connection() as db:
        statuses = [r[0] for r in db.execute("SELECT status FROM transfers WHERE plan_id = ?", (plan_id,))]
        if any(s in ("submitted", "unknown") for s in statuses):
            status, error = "settling", "a transfer outcome is unknown; reconcile before anything else"
        elif all(s == "confirmed" for s in statuses):
            status, error = "confirmed", None
        elif any(s == "confirmed" for s in statuses):
            status, error = "partial", "some transfers confirmed, others failed or were not attempted"
        else:
            status, error = "failed", "no transfer was confirmed"
        db.execute(
            "UPDATE plans SET status = ?, error = ? WHERE id = ? AND status = 'settling'", (status, error, plan_id)
        )
