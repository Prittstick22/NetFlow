from decimal import Decimal

import pytest

from app.finance import Invoice, calculate_netting


def test_balances_conserve_and_reject_invalid_invoices():
    result = calculate_netting(
        [Invoice("i1", "A", "B", 100), Invoice("i2", "B", "C", 40)]
    )

    assert result.balances == {"A": -100, "B": 60, "C": 40}
    assert sum(result.balances.values()) == 0

    with pytest.raises(ValueError, match="duplicate"):
        calculate_netting([Invoice("i1", "A", "B", 100), Invoice("i1", "B", "C", 40)])
    with pytest.raises(ValueError, match="positive"):
        calculate_netting([Invoice("i1", "A", "B", 0)])
    with pytest.raises(ValueError, match="differ"):
        calculate_netting([Invoice("i1", "A", "A", 100)])


def test_cycle_is_netted_deterministically():
    result = calculate_netting(
        [
            Invoice("i1", "A", "B", 1000),
            Invoice("i2", "B", "C", 800),
            Invoice("i3", "C", "A", 700),
        ]
    )

    assert result.transfers == (
        # A owes 300 after receiving 700; B is owed 200 and C is owed 100.
        result.transfers[0],
        result.transfers[1],
    )
    assert [(t.debtor_id, t.creditor_id, t.amount_minor) for t in result.transfers] == [
        ("A", "B", 200),
        ("A", "C", 100),
    ]
    assert result.metrics.gross_minor == 2500
    assert result.metrics.net_minor == 300
    assert result.metrics.avoided_minor == 2200
    assert result.metrics.reduction_pct == Decimal("88")
    assert result.metrics.gross_count == 3
    assert result.metrics.net_count == 2


def test_explicit_participant_order_keeps_disconnected_zero_balances():
    result = calculate_netting(
        [Invoice("i1", "B", "A", 50)], participant_ids=["A", "B", "C"]
    )

    assert result.balances == {"A": 50, "B": -50, "C": 0}
    assert len(result.transfers) == 1
    assert (result.transfers[0].debtor_id, result.transfers[0].creditor_id, result.transfers[0].amount_minor) == (
        "B",
        "A",
        50,
    )


def test_empty_invoices_have_no_authoritative_reduction_percentage():
    result = calculate_netting([])

    assert result.balances == {}
    assert result.transfers == ()
    assert result.metrics.gross_minor == 0
    assert result.metrics.reduction_pct is None
