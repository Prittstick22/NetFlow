"""Settlement orchestration tests with a fake adapter (no network, no keys)."""
import asyncio
import json
from pathlib import Path

import pytest

from app.database import connection, initialise
from app.integrations.solana import settlement
from app.integrations.solana.adapter import SettlementError
from app.models.invoices import PlanRequest
from app.services.plans import create_plan, get_plan

FIXTURES = Path(__file__).parent / "fixtures"
SMALL = json.loads((FIXTURES / "demo_invoices.json").read_text())["cases"]["small_value_devnet_demo"]["invoices"]


class FakeAdapter:
    def __init__(self, outcomes=None, preflight_error=None, reconcile_to="confirmed"):
        self.outcomes = list(outcomes or [])
        self.preflight_error = preflight_error
        self.reconcile_to = reconcile_to
        self.executed, self.reconciled, self.n = [], [], 0

    async def preflight(self, transfers):
        if self.preflight_error:
            raise SettlementError(self.preflight_error)

    async def execute_transfer(self, t, journal):
        self.n += 1
        sig = f"sig{self.n}"
        journal(t["id"], sig, 1000)
        self.executed.append(t["id"])
        status = self.outcomes.pop(0) if self.outcomes else "confirmed"
        return {"id": t["id"], "status": status, "signature": sig, "error": None}

    async def reconcile(self, sig, lvbh):
        self.reconciled.append((sig, lvbh))
        return self.reconcile_to

    async def close(self):
        pass


@pytest.fixture
def plan_id(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "t.sqlite3"))
    initialise()
    plan = create_plan(PlanRequest(
        participants=[{"id": p, "name": f"Company {p}"} for p in "ABC"], invoices=SMALL, currency="USD"))
    return plan["id"]


def approve(pid, who="ABC"):
    with connection() as db:
        db.executemany("INSERT INTO approvals (plan_id, participant_id) VALUES (?, ?)", [(pid, p) for p in who])
        db.execute("UPDATE plans SET status = 'approved' WHERE id = ?", (pid,))


def run(coro):
    return asyncio.run(coro)


def test_happy_path_confirms_and_journals(plan_id):
    approve(plan_id)
    fake = FakeAdapter()
    plan = run(settlement.settle_plan(plan_id, "key-1", adapter=fake))
    assert plan["status"] == "confirmed"
    assert [(t["id"], t["amount_minor"], t["status"]) for t in plan["transfers"]] == [
        ("t1", 200, "confirmed"), ("t2", 100, "confirmed")]
    assert all(t["signature"] for t in plan["transfers"])
    assert [r["status"] for r in settlement.settlement_records(plan_id)] == ["confirmed", "confirmed"]


def test_same_idempotency_key_does_not_execute_twice(plan_id):
    approve(plan_id)
    fake = FakeAdapter()
    run(settlement.settle_plan(plan_id, "key-1", adapter=fake))
    again = run(settlement.settle_plan(plan_id, "key-1", adapter=fake))
    assert fake.executed == ["t1", "t2"]
    assert again["status"] == "confirmed"


def test_new_key_after_settlement_is_conflict(plan_id):
    approve(plan_id)
    fake = FakeAdapter()
    run(settlement.settle_plan(plan_id, "key-1", adapter=fake))
    with pytest.raises(settlement.SettleConflict):
        run(settlement.settle_plan(plan_id, "key-2", adapter=fake))
    assert fake.executed == ["t1", "t2"]


def test_unapproved_or_missing_consent_rejected(plan_id):
    fake = FakeAdapter()
    with pytest.raises(settlement.SettleConflict):
        run(settlement.settle_plan(plan_id, "k", adapter=fake))
    approve(plan_id, who="AB")
    with pytest.raises(settlement.SettleConflict):
        run(settlement.settle_plan(plan_id, "k2", adapter=fake))
    assert fake.executed == []


def test_missing_idempotency_key_rejected(plan_id):
    approve(plan_id)
    with pytest.raises(settlement.SettleInvalid):
        run(settlement.settle_plan(plan_id, "", adapter=FakeAdapter()))


def test_preflight_failure_sends_nothing_and_stays_approved(plan_id):
    approve(plan_id)
    fake = FakeAdapter(preflight_error="balance too low")
    with pytest.raises(settlement.SettleInvalid):
        run(settlement.settle_plan(plan_id, "k", adapter=fake))
    assert fake.executed == []
    assert get_plan(plan_id)["status"] == "approved"


def test_unknown_stops_execution_and_reconcile_never_resends(plan_id):
    approve(plan_id)
    fake = FakeAdapter(outcomes=["unknown"])
    plan = run(settlement.settle_plan(plan_id, "k", adapter=fake))
    assert fake.executed == ["t1"]  # t2 not attempted while t1 is unresolved
    assert plan["status"] == "settling"
    assert [t["status"] for t in plan["transfers"]] == ["unknown", "pending"]
    # repeat settle with new key cannot re-execute while settling
    with pytest.raises(settlement.SettleConflict):
        run(settlement.settle_plan(plan_id, "k2", adapter=fake))
    plan = run(settlement.reconcile_plan(plan_id, adapter=fake))
    assert fake.reconciled == [("sig1", 1000)]
    assert fake.executed == ["t1"]
    assert plan["transfers"][0]["status"] == "confirmed"


def test_expired_unknown_becomes_failed(plan_id):
    approve(plan_id)
    fake = FakeAdapter(outcomes=["unknown"], reconcile_to="expired")
    run(settlement.settle_plan(plan_id, "k", adapter=fake))
    plan = run(settlement.reconcile_plan(plan_id, adapter=fake))
    assert plan["transfers"][0]["status"] == "failed"


def test_partial_when_one_fails(plan_id):
    approve(plan_id)
    plan = run(settlement.settle_plan(plan_id, "k", adapter=FakeAdapter(outcomes=["confirmed", "failed"])))
    assert plan["status"] == "partial"


def test_tampered_transfer_amount_rejected(plan_id):
    approve(plan_id)
    plan = get_plan(plan_id)
    plan["transfers"][0]["amount_minor"] += 1
    with pytest.raises(settlement.SettleInvalid):
        settlement.verify_plan(plan)


def test_same_key_can_retry_after_preflight_failure(plan_id):
    approve(plan_id)
    with pytest.raises(settlement.SettleInvalid):
        run(settlement.settle_plan(plan_id, "k", adapter=FakeAdapter(preflight_error="no SOL")))
    fake = FakeAdapter()
    plan = run(settlement.settle_plan(plan_id, "k", adapter=fake))
    assert fake.executed == ["t1", "t2"] and plan["status"] == "confirmed"
