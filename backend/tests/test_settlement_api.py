"""Approve/settle/reconcile API tests (#13).

Uses an offline FakeAdapter with the same interface as Dev's SolanaAdapter.
Signatures here are test placeholders, never shown as real devnet results.
"""
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.api.plans import adapter_factory
from app.integrations.solana.adapter import SettlementError
from app.main import app

PARTICIPANTS = [{"id": p, "name": f"Company {p}"} for p in "ABC"]
CYCLE = [
    {"invoice_id": "i1", "debtor_id": "A", "creditor_id": "B", "amount_minor": 1000},
    {"invoice_id": "i2", "debtor_id": "B", "creditor_id": "C", "amount_minor": 800},
    {"invoice_id": "i3", "debtor_id": "C", "creditor_id": "A", "amount_minor": 700},
]  # -> t1 A->B 200, t2 A->C 100


class FakeAdapter:
    """outcomes: per transfer call, one of confirmed | sim_fail | unknown | chain_fail |
    raise_before_journal | raise_after_journal."""

    instances: list["FakeAdapter"] = []

    def __init__(self, outcomes=None, preflight_error=None, reconcile_result="confirmed"):
        self.outcomes = list(outcomes or [])
        self.preflight_error = preflight_error
        self.reconcile_result = reconcile_result
        self.executed: list[str] = []
        self.reconciled: list[str] = []
        self.closed = False
        FakeAdapter.instances.append(self)

    async def preflight(self, transfers):
        if self.preflight_error:
            raise SettlementError(self.preflight_error)

    async def execute_transfer(self, transfer, journal):
        tid = transfer["id"]
        self.executed.append(tid)
        outcome = self.outcomes.pop(0) if self.outcomes else "confirmed"
        sig = f"TEST-ONLY-SIG-{tid}"
        if outcome == "raise_before_journal":
            raise ConnectionError("rpc down")
        if outcome == "sim_fail":
            return {"id": tid, "status": "failed", "signature": None, "error": "simulation failed, not broadcast"}
        journal(tid, sig, 1234)
        if outcome == "raise_after_journal":
            raise TimeoutError("lost connection")
        status = {"confirmed": "confirmed", "unknown": "unknown", "chain_fail": "failed"}[outcome]
        return {"id": tid, "status": status, "signature": sig, "error": None if status == "confirmed" else outcome}

    async def reconcile(self, signature, last_valid_block_height=None):
        self.reconciled.append(signature)
        return self.reconcile_result

    async def close(self):
        self.closed = True


@pytest.fixture
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test.sqlite3"
    monkeypatch.setenv("DATABASE_PATH", str(db_path))
    FakeAdapter.instances.clear()
    with TestClient(app) as c:
        c.db_path = db_path
        c.use = lambda **kw: app.dependency_overrides.__setitem__(adapter_factory, lambda: lambda: FakeAdapter(**kw))
        c.use()
        yield c
    app.dependency_overrides.clear()


def new_plan(client, invoices=CYCLE):
    res = client.post("/plans", json={"participants": PARTICIPANTS, "invoices": invoices, "currency": "USD"})
    assert res.status_code == 201
    return res.json()


def approve(client, plan_id, ids=("A", "B", "C"), **extra):
    return client.post(f"/plans/{plan_id}/approve", json={"consenting_participant_ids": list(ids), "confirm": True, **extra})


def settle(client, plan_id, key="key-1"):
    return client.post(f"/plans/{plan_id}/settle", headers={"Idempotency-Key": key})


def approved_plan(client):
    plan = new_plan(client)
    assert approve(client, plan["id"]).json()["status"] == "approved"
    return plan


# ------------------------------------------------------------------ approve

def test_plan_exposes_content_hash(client):
    plan = new_plan(client)
    assert len(plan["content_hash"]) == 64
    assert all(t["explorer_url"] is None for t in plan["transfers"])


def test_all_involved_participants_must_consent(client):
    plan = new_plan(client)
    res = approve(client, plan["id"], ids=["A", "B"])
    assert res.status_code == 200
    assert res.json()["status"] == "proposed"
    assert res.json()["approved_participant_ids"] == ["A", "B"]
    res = approve(client, plan["id"], ids=["C"])
    assert res.json()["status"] == "approved"


def test_approve_with_matching_plan_hash(client):
    plan = new_plan(client)
    assert approve(client, plan["id"], plan_hash=plan["content_hash"]).json()["status"] == "approved"


def test_approve_with_wrong_plan_hash_is_409(client):
    plan = new_plan(client)
    other = new_plan(client, invoices=[CYCLE[0]])
    assert approve(client, plan["id"], plan_hash=other["content_hash"]).status_code == 409


@pytest.mark.parametrize(
    "body",
    [
        {"consenting_participant_ids": ["A", "B", "C"], "confirm": False},
        {"consenting_participant_ids": ["A", "B", "C"], "confirm": "true"},
        {"consenting_participant_ids": ["A", "B", "C"]},
        {"consenting_participant_ids": [], "confirm": True},
        {"consenting_participant_ids": ["A", "Z"], "confirm": True},
        {"consenting_participant_ids": ["A", "A"], "confirm": True},
    ],
)
def test_invalid_approval_is_422_and_records_nothing(client, body):
    plan = new_plan(client)
    assert client.post(f"/plans/{plan['id']}/approve", json=body).status_code == 422
    assert client.get(f"/plans/{plan['id']}").json()["approved_participant_ids"] == []


def test_approve_unknown_plan_is_404(client):
    assert approve(client, "nope").status_code == 404


def test_approve_after_approved_is_409(client):
    plan = approved_plan(client)
    assert approve(client, plan["id"]).status_code == 409


# ------------------------------------------------------------------ settle

def test_settle_requires_approval(client):
    plan = new_plan(client)
    assert settle(client, plan["id"]).status_code == 409
    assert FakeAdapter.instances == []


def test_settle_requires_idempotency_key(client):
    plan = approved_plan(client)
    assert client.post(f"/plans/{plan['id']}/settle").status_code == 422


def test_settle_happy_path_records_signatures(client):
    plan = approved_plan(client)
    res = settle(client, plan["id"])
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "confirmed"
    assert [(t["status"], t["signature"]) for t in body["transfers"]] == [
        ("confirmed", "TEST-ONLY-SIG-t1"),
        ("confirmed", "TEST-ONLY-SIG-t2"),
    ]
    assert body["transfers"][0]["explorer_url"].endswith("TEST-ONLY-SIG-t1?cluster=devnet")
    assert FakeAdapter.instances[0].closed


def test_settle_twice_same_key_replays_without_executing(client):
    plan = approved_plan(client)
    first = settle(client, plan["id"]).json()
    second = settle(client, plan["id"]).json()
    assert second == first
    assert len(FakeAdapter.instances) == 1


def test_settle_twice_new_key_is_409(client):
    plan = approved_plan(client)
    settle(client, plan["id"], "k1")
    assert settle(client, plan["id"], "k2").status_code == 409
    assert len(FakeAdapter.instances) == 1


def test_key_reused_for_other_plan_is_409(client):
    a, b = approved_plan(client), approved_plan(client)
    settle(client, a["id"], "same")
    assert settle(client, b["id"], "same").status_code == 409


def test_first_transfer_fails_stops_and_marks_failed(client):
    client.use(outcomes=["chain_fail"])
    plan = approved_plan(client)
    body = settle(client, plan["id"]).json()
    assert body["status"] == "failed"
    assert [t["status"] for t in body["transfers"]] == ["failed", "pending"]
    assert body["transfers"][0]["signature"] == "TEST-ONLY-SIG-t1"  # actual signature kept
    assert body["transfers"][0]["explorer_url"] is None
    assert FakeAdapter.instances[0].executed == ["t1"]


def test_partial_settlement_recorded(client):
    client.use(outcomes=["confirmed", "sim_fail"])
    body = settle(client, approved_plan(client)["id"]).json()
    assert body["status"] == "partial"
    assert [t["status"] for t in body["transfers"]] == ["confirmed", "failed"]
    assert body["transfers"][1]["signature"] is None
    assert "simulation failed" in body["transfers"][1]["error"]


def test_unknown_outcome_stops_and_stays_settling(client):
    client.use(outcomes=["unknown"])
    body = settle(client, approved_plan(client)["id"]).json()
    assert body["status"] == "settling"
    assert [t["status"] for t in body["transfers"]] == ["unknown", "pending"]
    assert FakeAdapter.instances[0].executed == ["t1"]


def test_exception_after_journal_is_unknown_not_failed(client):
    client.use(outcomes=["raise_after_journal"])
    body = settle(client, approved_plan(client)["id"]).json()
    assert body["transfers"][0]["status"] == "unknown"
    assert body["transfers"][0]["signature"] == "TEST-ONLY-SIG-t1"
    assert body["status"] == "settling"


def test_exception_before_journal_is_failed_and_unsigned(client):
    client.use(outcomes=["raise_before_journal"])
    body = settle(client, approved_plan(client)["id"]).json()
    assert body["transfers"][0]["status"] == "failed"
    assert body["transfers"][0]["signature"] is None
    assert body["status"] == "failed"


def test_preflight_failure_sends_nothing_and_allows_retry(client):
    client.use(preflight_error="A has insufficient balance")
    plan = approved_plan(client)
    res = settle(client, plan["id"], "k1")
    assert res.status_code == 503
    after = client.get(f"/plans/{plan['id']}").json()
    assert after["status"] == "approved"
    assert "insufficient" in after["error"]
    assert FakeAdapter.instances[0].executed == []

    client.use()
    assert settle(client, plan["id"], "k1").json()["status"] == "confirmed"


def test_unconfigured_solana_is_503_and_plan_unchanged(client):
    def broken():
        raise SettlementError("SOLANA_CLUSTER must be 'devnet'")
    app.dependency_overrides[adapter_factory] = lambda: broken
    plan = approved_plan(client)
    assert settle(client, plan["id"]).status_code == 503
    assert client.get(f"/plans/{plan['id']}").json()["status"] == "approved"


def test_fully_offset_plan_settles_with_no_transfers(client):
    invoices = [
        {"invoice_id": "o1", "debtor_id": "A", "creditor_id": "B", "amount_minor": 100},
        {"invoice_id": "o2", "debtor_id": "B", "creditor_id": "A", "amount_minor": 100},
    ]
    plan = new_plan(client, invoices)
    approve(client, plan["id"], ids=["A", "B"])
    body = settle(client, plan["id"]).json()
    assert body["status"] == "confirmed" and body["transfers"] == []
    assert FakeAdapter.instances[0].executed == []


def test_tampered_approval_hash_blocks_settlement(client):
    plan = new_plan(client)
    approve(client, plan["id"], ids=["A", "B"])
    with sqlite3.connect(client.db_path) as db:
        db.execute("INSERT INTO approvals (plan_id, participant_id, plan_hash) VALUES (?, 'C', 'other')", (plan["id"],))
        db.execute("UPDATE plans SET status = 'approved' WHERE id = ?", (plan["id"],))
    assert settle(client, plan["id"]).status_code == 409
    assert FakeAdapter.instances == []


def test_missing_consent_blocks_settlement_even_if_status_forced(client):
    plan = new_plan(client)
    approve(client, plan["id"], ids=["A"])
    with sqlite3.connect(client.db_path) as db:
        db.execute("UPDATE plans SET status = 'approved' WHERE id = ?", (plan["id"],))
    res = settle(client, plan["id"])
    assert res.status_code == 409 and "missing consent" in res.json()["detail"]


def test_signature_is_write_once(client):
    plan = approved_plan(client)
    settle(client, plan["id"])
    with sqlite3.connect(client.db_path) as db:
        with pytest.raises(sqlite3.IntegrityError, match="write-once"):
            db.execute("UPDATE transfers SET signature = 'other' WHERE plan_id = ?", (plan["id"],))


# ------------------------------------------------------------------ reconcile

def test_reconcile_confirms_unknown_without_resending(client):
    client.use(outcomes=["unknown"])
    plan = approved_plan(client)
    settle(client, plan["id"])
    client.use(reconcile_result="confirmed")
    body = client.post(f"/plans/{plan['id']}/reconcile").json()
    reconciler = FakeAdapter.instances[-1]
    assert reconciler.executed == [] and reconciler.reconciled == ["TEST-ONLY-SIG-t1"]
    assert [t["status"] for t in body["transfers"]] == ["confirmed", "pending"]
    assert body["status"] == "partial"


def test_reconcile_expired_marks_failed(client):
    client.use(outcomes=["unknown"])
    plan = approved_plan(client)
    settle(client, plan["id"])
    client.use(reconcile_result="expired")
    body = client.post(f"/plans/{plan['id']}/reconcile").json()
    assert body["transfers"][0]["status"] == "failed"
    assert body["status"] == "failed"


def test_reconcile_still_unknown_stays_settling(client):
    client.use(outcomes=["unknown"])
    plan = approved_plan(client)
    settle(client, plan["id"])
    client.use(reconcile_result="unknown")
    assert client.post(f"/plans/{plan['id']}/reconcile").json()["status"] == "settling"


def test_reconcile_only_for_settling_plans(client):
    assert client.post(f"/plans/{new_plan(client)['id']}/reconcile").status_code == 409
