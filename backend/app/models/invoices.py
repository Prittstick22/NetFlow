"""Invoice ingestion contract (issue #11).

All money is integer USD cents (amount_minor). Validation is strict: floats,
numeric strings and booleans are rejected rather than coerced, so no amount is
ever silently rounded or reinterpreted.
"""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr, model_validator

Id = StrictStr


class Participant(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: Id = Field(min_length=1, max_length=64)
    name: StrictStr = Field(min_length=1, max_length=200)


class Invoice(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    invoice_id: Id = Field(min_length=1, max_length=64)
    debtor_id: Id = Field(min_length=1, max_length=64)
    creditor_id: Id = Field(min_length=1, max_length=64)
    amount_minor: StrictInt = Field(gt=0)

    @model_validator(mode="after")
    def no_self_debt(self) -> "Invoice":
        if self.debtor_id == self.creditor_id:
            raise ValueError(
                f"invoice {self.invoice_id!r}: debtor and creditor must differ"
            )
        return self


class PlanRequest(BaseModel):
    """Body of POST /plans (see docs/API.md)."""

    model_config = ConfigDict(extra="forbid")

    participants: list[Participant] = Field(min_length=2)
    invoices: list[Invoice] = Field(min_length=1)
    currency: Literal["USD"]

    @model_validator(mode="after")
    def cross_checks(self) -> "PlanRequest":
        errors: list[str] = []

        participant_ids = [p.id for p in self.participants]
        dup_participants = _duplicates(participant_ids)
        if dup_participants:
            errors.append(f"duplicate participant ids: {dup_participants}")

        dup_invoices = _duplicates([i.invoice_id for i in self.invoices])
        if dup_invoices:
            errors.append(f"duplicate invoice ids: {dup_invoices}")

        known = set(participant_ids)
        for inv in self.invoices:
            unknown = [p for p in (inv.debtor_id, inv.creditor_id) if p not in known]
            if unknown:
                errors.append(f"invoice {inv.invoice_id!r}: unknown parties {unknown}")

        if errors:
            raise ValueError("; ".join(errors))
        return self


def _duplicates(values: list[str]) -> list[str]:
    seen: set[str] = set()
    dups: list[str] = []
    for v in values:
        if v in seen and v not in dups:
            dups.append(v)
        seen.add(v)
    return dups
