from app.finance import Invoice, calculate_netting


def test_large_network_preserves_each_participant_balance():
    invoices = [
        Invoice("i01", "A", "B", 1_000_000_000),
        Invoice("i02", "B", "C", 750_000_000),
        Invoice("i03", "C", "D", 500_000_000),
        Invoice("i04", "D", "E", 250_000_000),
        Invoice("i05", "E", "F", 125_000_000),
        Invoice("i06", "F", "A", 100_000_000),
        Invoice("i07", "G", "H", 42_000_000),
        Invoice("i08", "H", "I", 17_000_000),
        Invoice("i09", "I", "G", 9_000_000),
        Invoice("i10", "J", "K", 3_000_000),
    ]
    result = calculate_netting(invoices)

    assert sum(result.balances.values()) == 0
    assert result.metrics.gross_minor == sum(invoice.amount_minor for invoice in invoices)
    assert result.metrics.net_minor == sum(transfer.amount_minor for transfer in result.transfers)
    for participant_id, balance in result.balances.items():
        outgoing = sum(
            transfer.amount_minor
            for transfer in result.transfers
            if transfer.debtor_id == participant_id
        )
        incoming = sum(
            transfer.amount_minor
            for transfer in result.transfers
            if transfer.creditor_id == participant_id
        )
        assert incoming - outgoing == balance


def test_large_amounts_remain_exact_in_integer_minor_units():
    result = calculate_netting(
        [
            Invoice("large-1", "payer", "first", 10**18),
            Invoice("large-2", "first", "second", 1),
        ]
    )

    assert result.balances == {"payer": -(10**18), "first": 10**18 - 1, "second": 1}
    assert [(t.debtor_id, t.creditor_id, t.amount_minor) for t in result.transfers] == [
        ("payer", "first", 10**18 - 1),
        ("payer", "second", 1),
    ]


def test_participant_order_makes_equal_residuals_reproducible():
    invoices = [
        Invoice("order-1", "A", "C", 100),
        Invoice("order-2", "B", "D", 100),
    ]
    first = calculate_netting(invoices, participant_ids=["A", "B", "C", "D"])
    second = calculate_netting(invoices, participant_ids=["A", "B", "C", "D"])

    assert first.transfers == second.transfers
    assert [(t.debtor_id, t.creditor_id, t.amount_minor) for t in first.transfers] == [
        ("A", "C", 100),
        ("B", "D", 100),
    ]
