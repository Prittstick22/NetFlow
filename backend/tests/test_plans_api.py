import json
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

FIXTURES = Path(__file__).parent / "fixtures"
PARTICIPANTS = [{"id": p, "name": f"Company {p}"} for p in "ABC"]
CYCLE = json.loads((FIXTURES / "demo_invoices.json").read_text())["cases"]["three_company_cycle"]["invoices"]


@pytest.fixture
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test.sqlite3"
    monkeypatch.setenv("DATABASE_PATH", str(db_path))
    with TestClient(app) as c:
        c.db_path = db_path
        yield c


def body(invoices=CYCLE, participants=PARTICIPANTS):
    return {"participants": participants, "invoices": invoices, "currency": "USD"}


def test_create_and_get_plan_matches_shared_fixture(client):
    res = client.post("/plans", json=body())
    assert res.status_code == 201
    plan = res.json()

    assert plan["status"] == "proposed"
    assert plan["currency"] == "USD"
    assert plan["invoices"] == CYCLE
    assert plan["balances"] == [
        {"participant_id": "A", "amount_minor": -300000},
        {"participant_id": "B", "amount_minor": 200000},
        {"participant_id": "C", "amount_minor": 100000},
    ]
    assert plan["transfers"] == [
        {"id": "t1", "debtor_id": "A", "creditor_id": "B", "amount_minor": 200000, "status": "pending", "signature": None, "error": None, "explorer_url": None},
        {"id": "t2", "debtor_id": "A", "creditor_id": "C", "amount_minor": 100000, "status": "pending", "signature": None, "error": None, "explorer_url": None},
    ]
    assert plan["metrics"] == {
        "gross_minor": 2500000, "net_minor": 300000, "avoided_minor": 2200000,
        "reduction_pct": 88.0, "gross_count": 3, "net_count": 2,
    }
    assert plan["approved_participant_ids"] == []

    assert client.get(f"/plans/{plan['id']}").json() == plan


def test_each_post_creates_a_new_plan_id(client):
    a = client.post("/plans", json=body()).json()["id"]
    b = client.post("/plans", json=body()).json()["id"]
    assert a != b
    assert client.get(f"/plans/{a}").status_code == 200


def test_plan_survives_restart(client):
    plan_id = client.post("/plans", json=body()).json()["id"]
    with TestClient(app) as again:
        assert again.get(f"/plans/{plan_id}").json()["id"] == plan_id


def test_unknown_plan_is_404(client):
    assert client.get("/plans/does-not-exist").status_code == 404


@pytest.mark.parametrize(
    "invoices",
    [
        [CYCLE[0], CYCLE[0]],                                                   # duplicate id
        [{**CYCLE[0], "creditor_id": "A"}],                                     # self debt
        [{**CYCLE[0], "amount_minor": 0}],                                      # zero
        [{**CYCLE[0], "amount_minor": 10.5}],                                   # float
        [{**CYCLE[0], "amount_minor": "100"}],                                  # string
        [{**CYCLE[0], "debtor_id": "Z"}],                                       # unknown party
    ],
)
def test_invalid_invoices_return_422_and_store_nothing(client, invoices):
    res = client.post("/plans", json=body(invoices))
    assert res.status_code == 422
    with sqlite3.connect(client.db_path) as db:
        assert db.execute("SELECT COUNT(*) FROM plans").fetchone()[0] == 0


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE invoices SET amount_minor = 1",
        "DELETE FROM invoices",
        "UPDATE plans SET payload = '{}'",
        "DELETE FROM plans",
        "UPDATE transfers SET amount_minor = 1",
        "DELETE FROM transfers",
    ],
)
def test_database_refuses_to_change_plan_contents(client, sql):
    client.post("/plans", json=body())
    with sqlite3.connect(client.db_path) as db:
        with pytest.raises(sqlite3.IntegrityError, match="immutable|cannot be deleted"):
            db.execute(sql)


def test_status_fields_can_still_move_forward(client):
    plan_id = client.post("/plans", json=body()).json()["id"]
    with sqlite3.connect(client.db_path) as db:
        db.execute("UPDATE plans SET status = 'approved' WHERE id = ?", (plan_id,))
        db.execute("UPDATE transfers SET status = 'submitted' WHERE plan_id = ? AND id = 't1'", (plan_id,))
        db.execute("INSERT INTO approvals (plan_id, participant_id) VALUES (?, 'A')", (plan_id,))
    plan = client.get(f"/plans/{plan_id}").json()
    assert plan["status"] == "approved"
    assert plan["transfers"][0]["status"] == "submitted"
    assert plan["approved_participant_ids"] == ["A"]
