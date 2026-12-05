"""Pure calculations for invoice balances and deterministic netting.

Amounts are integer minor units throughout. This module has no persistence,
network, wallet, or transaction-signing responsibilities.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable, Mapping, Sequence


@dataclass(frozen=True)
class Invoice:
    invoice_id: str
    debtor_id: str
    creditor_id: str
    amount_minor: int


@dataclass(frozen=True)
class Transfer:
    debtor_id: str
    creditor_id: str
    amount_minor: int


@dataclass(frozen=True)
class Metrics:
    gross_minor: int
    net_minor: int
    avoided_minor: int
    reduction_pct: Decimal | None
    gross_count: int
    net_count: int


@dataclass(frozen=True)
class NettingResult:
    balances: dict[str, int]
    transfers: tuple[Transfer, ...]
    metrics: Metrics


def _normalise_invoice(invoice: Invoice | Mapping[str, object]) -> Invoice:
    if isinstance(invoice, Invoice):
        return invoice
    try:
        return Invoice(
            invoice_id=invoice["invoice_id"],  # type: ignore[arg-type]
            debtor_id=invoice["debtor_id"],  # type: ignore[arg-type]
            creditor_id=invoice["creditor_id"],  # type: ignore[arg-type]
            amount_minor=invoice["amount_minor"],  # type: ignore[arg-type]
        )
    except (KeyError, TypeError) as exc:
        raise ValueError("invoice must contain invoice_id, debtor_id, creditor_id, and amount_minor") from exc


def _validate_invoice(invoice: Invoice, seen_ids: set[str]) -> None:
    if not isinstance(invoice.invoice_id, str) or not invoice.invoice_id:
        raise ValueError("invoice_id must be a non-empty string")
    if invoice.invoice_id in seen_ids:
        raise ValueError(f"duplicate invoice_id: {invoice.invoice_id}")
    if not isinstance(invoice.debtor_id, str) or not invoice.debtor_id:
        raise ValueError("debtor_id must be a non-empty string")
    if not isinstance(invoice.creditor_id, str) or not invoice.creditor_id:
        raise ValueError("creditor_id must be a non-empty string")
    if invoice.debtor_id == invoice.creditor_id:
        raise ValueError("debtor_id and creditor_id must differ")
    if isinstance(invoice.amount_minor, bool) or not isinstance(invoice.amount_minor, int):
        raise ValueError("amount_minor must be an integer")
    if invoice.amount_minor <= 0:
        raise ValueError("amount_minor must be positive")


def calculate_netting(
    invoices: Iterable[Invoice | Mapping[str, object]],
    participant_ids: Sequence[str] | None = None,
) -> NettingResult:
    """Return conserved balances and deterministic transfers for ``invoices``.

    Participants retain first-seen order unless ``participant_ids`` supplies
    an explicit order. Negative balances pay positive balances by repeatedly
    transferring the smaller outstanding amount.
    """

    normalised = tuple(_normalise_invoice(invoice) for invoice in invoices)
    seen_ids: set[str] = set()
    balances: dict[str, int] = {}

    if participant_ids is not None:
        for participant_id in participant_ids:
            if not isinstance(participant_id, str) or not participant_id:
                raise ValueError("participant_ids must contain non-empty strings")
            if participant_id in balances:
                raise ValueError(f"duplicate participant_id: {participant_id}")
            balances[participant_id] = 0

    for invoice in normalised:
        _validate_invoice(invoice, seen_ids)
        seen_ids.add(invoice.invoice_id)
        balances.setdefault(invoice.debtor_id, 0)
        balances.setdefault(invoice.creditor_id, 0)
        balances[invoice.debtor_id] -= invoice.amount_minor
        balances[invoice.creditor_id] += invoice.amount_minor

    if sum(balances.values()) != 0:
        raise ValueError("balances must conserve to zero")

    outstanding = list(balances.items())
    debtors = [[participant_id, -balance] for participant_id, balance in outstanding if balance < 0]
    creditors = [[participant_id, balance] for participant_id, balance in outstanding if balance > 0]
    transfers: list[Transfer] = []
    debtor_index = creditor_index = 0

    while debtor_index < len(debtors) and creditor_index < len(creditors):
        debtor_id, debt = debtors[debtor_index]
        creditor_id, credit = creditors[creditor_index]
        amount = min(debt, credit)
        transfers.append(Transfer(debtor_id, creditor_id, amount))
        debtors[debtor_index][1] -= amount
        creditors[creditor_index][1] -= amount
        if debtors[debtor_index][1] == 0:
            debtor_index += 1
        if creditors[creditor_index][1] == 0:
            creditor_index += 1

    if any(amount for _, amount in debtors) or any(amount for _, amount in creditors):
        raise ValueError("unable to settle all residual balances")

    gross_minor = sum(invoice.amount_minor for invoice in normalised)
    net_minor = sum(transfer.amount_minor for transfer in transfers)
    reduction_pct = None if gross_minor == 0 else Decimal(gross_minor - net_minor) * 100 / Decimal(gross_minor)
    metrics = Metrics(
        gross_minor=gross_minor,
        net_minor=net_minor,
        avoided_minor=gross_minor - net_minor,
        reduction_pct=reduction_pct,
        gross_count=len(normalised),
        net_count=len(transfers),
    )
    return NettingResult(dict(balances), tuple(transfers), metrics)
