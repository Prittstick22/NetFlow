"""Parse an invoice CSV into invoice dicts for PlanRequest (issue #11).

Columns: invoice_id,debtor_id,creditor_id,amount_minor. amount_minor must be a
plain positive integer of cents (digits only: no decimals, signs, exponents or
separators). The whole file is rejected if any row is bad; rows are never
skipped silently. Cross-row rules (duplicates, unknown parties) are enforced by
PlanRequest.
"""
import csv
import io
import re

COLUMNS = ["invoice_id", "debtor_id", "creditor_id", "amount_minor"]
_DIGITS = re.compile(r"[0-9]+")


class InvoiceCSVError(ValueError):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


def parse_invoice_csv(text: str) -> list[dict]:
    reader = csv.reader(io.StringIO(text.lstrip("﻿")))
    header = next(reader, None)
    if header is None or [h.strip() for h in header] != COLUMNS:
        raise InvoiceCSVError([f"header must be exactly: {','.join(COLUMNS)}"])

    invoices: list[dict] = []
    errors: list[str] = []
    for line_no, row in enumerate(reader, start=2):
        if not any(cell.strip() for cell in row):
            continue
        if len(row) != len(COLUMNS):
            errors.append(f"line {line_no}: expected {len(COLUMNS)} columns, got {len(row)}")
            continue
        invoice_id, debtor_id, creditor_id, amount = (c.strip() for c in row)
        if not _DIGITS.fullmatch(amount) or int(amount) <= 0:
            errors.append(
                f"line {line_no}: amount_minor must be a positive whole number of cents, got {amount!r}"
            )
            continue
        invoices.append(
            {
                "invoice_id": invoice_id,
                "debtor_id": debtor_id,
                "creditor_id": creditor_id,
                "amount_minor": int(amount),
            }
        )

    if errors:
        raise InvoiceCSVError(errors)
    if not invoices:
        raise InvoiceCSVError(["no invoices in file"])
    return invoices
