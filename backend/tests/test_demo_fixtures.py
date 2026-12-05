import json
from pathlib import Path

import pytest

from app.finance import calculate_netting


FIXTURES = Path(__file__).parent / "fixtures"


def _load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_demo_fixtures_match_expected_results_and_conserve():
    invoice_data = _load_fixture("demo_invoices.json")
    expected_data = _load_fixture("demo_expected_results.json")

    assert invoice_data["currency"] == "USD"
    assert invoice_data["amount_unit"] == "cents"
    for case_name, case in invoice_data["cases"].items():
        result = calculate_netting(case["invoices"])
        expected = expected_data[case_name]

        assert result.balances == expected["balances"]
        assert sum(result.balances.values()) == 0
        assert [
            [transfer.debtor_id, transfer.creditor_id, transfer.amount_minor]
            for transfer in result.transfers
        ] == expected["transfers"]
        assert result.metrics.gross_minor == expected["gross_minor"]
        assert result.metrics.net_minor == expected["net_minor"]
        assert result.metrics.avoided_minor == expected["avoided_minor"]
        assert result.metrics.reduction_pct == expected["reduction_pct"]
        assert result.metrics.gross_count == expected["gross_count"]
        assert result.metrics.net_count == expected["net_count"]


@pytest.mark.parametrize(
    "invoices",
    [
        [
            {"invoice_id": "duplicate", "debtor_id": "A", "creditor_id": "B", "amount_minor": 100},
            {"invoice_id": "duplicate", "debtor_id": "B", "creditor_id": "C", "amount_minor": 50},
        ],
        [{"invoice_id": "negative", "debtor_id": "A", "creditor_id": "B", "amount_minor": -1}],
    ],
)
def test_invalid_demo_invoices_are_rejected(invoices):
    with pytest.raises(ValueError):
        calculate_netting(invoices)
