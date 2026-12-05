"""Create and load immutable settlement plans (issue #12).

The money maths is done only by William's finance engine (app.finance); this
module validates input, stores the engine's output exactly, and reads it back.
"""
import hashlib
import json
import uuid
from decimal import ROUND_HALF_UP, Decimal

from app.database import connection
from app.finance import calculate_netting
from app.integrations.solana.adapter import explorer_url
from app.models.invoices import PlanRequest


class PlanNotFound(LookupError):
    pass


def create_plan(request: PlanRequest) -> dict:
    participants = [p.model_dump() for p in request.participants]
    invoices = [i.model_dump() for i in request.invoices]

    result = calculate_netting(invoices, participant_ids=[p["id"] for p in participants])

    m = result.metrics
    balances = [
        {"participant_id": pid, "amount_minor": amount} for pid, amount in result.balances.items()
    ]
    transfers = [
        {"id": f"t{n + 1}", "debtor_id": t.debtor_id, "creditor_id": t.creditor_id, "amount_minor": t.amount_minor}
        for n, t in enumerate(result.transfers)
    ]
    payload = {
        "participants": participants,
        "balances": balances,
        "metrics": {
            "gross_minor": m.gross_minor,
            "net_minor": m.net_minor,
            "avoided_minor": m.avoided_minor,
            # Display-only percentage (not a money amount), rounded to 2 dp.
            "reduction_pct": _pct(m.reduction_pct),
            "gross_count": m.gross_count,
            "net_count": m.net_count,
        },
    }
    content_hash = plan_hash(request.currency, participants, invoices, balances, transfers)

    plan_id = uuid.uuid4().hex
    with connection() as db:
        db.execute(
            "INSERT INTO plans (id, currency, payload, content_hash) VALUES (?, ?, ?, ?)",
            (plan_id, request.currency, json.dumps(payload), content_hash),
        )
        db.executemany(
            "INSERT INTO invoices (plan_id, position, invoice_id, debtor_id, creditor_id, amount_minor)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            [
                (plan_id, n, i["invoice_id"], i["debtor_id"], i["creditor_id"], i["amount_minor"])
                for n, i in enumerate(invoices)
            ],
        )
        db.executemany(
            "INSERT INTO transfers (plan_id, id, position, debtor_id, creditor_id, amount_minor)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            [
                (plan_id, t["id"], n, t["debtor_id"], t["creditor_id"], t["amount_minor"])
                for n, t in enumerate(transfers)
            ],
        )
    return get_plan(plan_id)


def get_plan(plan_id: str) -> dict:
    with connection() as db:
        row = db.execute("SELECT * FROM plans WHERE id = ?", (plan_id,)).fetchone()
        if row is None:
            raise PlanNotFound(plan_id)
        invoices = db.execute(
            "SELECT invoice_id, debtor_id, creditor_id, amount_minor FROM invoices"
            " WHERE plan_id = ? ORDER BY position",
            (plan_id,),
        ).fetchall()
        transfers = db.execute(
            "SELECT id, debtor_id, creditor_id, amount_minor, status, signature, error FROM transfers"
            " WHERE plan_id = ? ORDER BY position",
            (plan_id,),
        ).fetchall()
        approvals = db.execute(
            "SELECT participant_id FROM approvals WHERE plan_id = ? ORDER BY participant_id",
            (plan_id,),
        ).fetchall()

    payload = json.loads(row["payload"])
    return {
        "id": row["id"],
        "status": row["status"],
        "currency": row["currency"],
        "content_hash": row["content_hash"],
        "participants": payload["participants"],
        "invoices": [dict(r) for r in invoices],
        "balances": payload["balances"],
        "transfers": [_transfer_view(r) for r in transfers],
        "metrics": payload["metrics"],
        "approved_participant_ids": [r["participant_id"] for r in approvals],
        "error": row["error"],
        "created_at": row["created_at"],
    }


def plan_hash(currency, participants, invoices, balances, transfers) -> str:
    """sha256 over the exact plan contents that participants consent to."""
    canonical = {
        "currency": currency,
        "participants": [{"id": p["id"], "name": p["name"]} for p in participants],
        "invoices": [
            {k: i[k] for k in ("invoice_id", "debtor_id", "creditor_id", "amount_minor")} for i in invoices
        ],
        "balances": [{k: b[k] for k in ("participant_id", "amount_minor")} for b in balances],
        "transfers": [
            {k: t[k] for k in ("id", "debtor_id", "creditor_id", "amount_minor")} for t in transfers
        ],
    }
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def _transfer_view(row) -> dict:
    t = dict(row)
    # Explorer links only for signatures the chain has confirmed.
    t["explorer_url"] = explorer_url(t["signature"]) if t["status"] == "confirmed" and t["signature"] else None
    return t


def _pct(value: Decimal | None) -> float | None:
    if value is None:
        return None
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
