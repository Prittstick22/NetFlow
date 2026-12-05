from fastapi.testclient import TestClient
from app.main import app

def test_health(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.sqlite3"))
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}


def test_preview_plan_returns_conserved_netting_result(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.sqlite3"))
    payload = {
        "participants": [
            {"id": "A", "name": "Company A"},
            {"id": "B", "name": "Company B"},
            {"id": "C", "name": "Company C"},
        ],
        "invoices": [
            {"invoice_id": "i1", "debtor_id": "A", "creditor_id": "B", "amount_minor": 1000},
            {"invoice_id": "i2", "debtor_id": "B", "creditor_id": "C", "amount_minor": 800},
            {"invoice_id": "i3", "debtor_id": "C", "creditor_id": "A", "amount_minor": 700},
        ],
        "currency": "USD",
    }

    with TestClient(app) as client:
        response = client.post("/plans/preview", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["balances"] == {"A": -300, "B": 200, "C": 100}
    assert body["metrics"]["net_minor"] == 300
    assert body["metrics"]["reduction_pct"] == 88
    assert body["transfers"] == [
        {"debtor_id": "A", "creditor_id": "B", "amount_minor": 200, "status": "pending"},
        {"debtor_id": "A", "creditor_id": "C", "amount_minor": 100, "status": "pending"},
    ]


def test_preview_plan_rejects_unknown_participants_and_float_amounts(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.sqlite3"))
    base = {
        "participants": [{"id": "A", "name": "Company A"}, {"id": "B", "name": "Company B"}],
        "invoices": [{"invoice_id": "i1", "debtor_id": "A", "creditor_id": "B", "amount_minor": 100}],
        "currency": "USD",
    }

    with TestClient(app) as client:
        unknown = {**base, "invoices": [{**base["invoices"][0], "creditor_id": "C"}]}
        float_amount = {**base, "invoices": [{**base["invoices"][0], "amount_minor": 100.5}]}
        unknown_response = client.post("/plans/preview", json=unknown)
        float_response = client.post("/plans/preview", json=float_amount)

    assert unknown_response.status_code == 422
    assert float_response.status_code == 422
