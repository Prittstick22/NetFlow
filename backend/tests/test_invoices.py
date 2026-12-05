import pytest
from pydantic import ValidationError

from app.models.invoices import PlanRequest
from app.services.invoice_csv import InvoiceCSVError, parse_invoice_csv

PARTICIPANTS = [
    {"id": "A", "name": "Company A"},
    {"id": "B", "name": "Company B"},
    {"id": "C", "name": "Company C"},
]


def request(invoices, participants=PARTICIPANTS, currency="USD"):
    return {"participants": participants, "invoices": invoices, "currency": currency}


def inv(invoice_id="i1", debtor="A", creditor="B", amount=100):
    return {"invoice_id": invoice_id, "debtor_id": debtor, "creditor_id": creditor, "amount_minor": amount}


def test_valid_request():
    plan = PlanRequest.model_validate(
        request([inv("i1", "A", "B", 1_000_000), inv("i2", "B", "C", 800_000), inv("i3", "C", "A", 700_000)])
    )
    assert [i.amount_minor for i in plan.invoices] == [1_000_000, 800_000, 700_000]


def test_large_amount_kept_exact():
    big = 10**18 + 1
    assert PlanRequest.model_validate(request([inv(amount=big)])).invoices[0].amount_minor == big


def test_duplicate_invoice_id_rejected():
    with pytest.raises(ValidationError, match="duplicate invoice ids"):
        PlanRequest.model_validate(request([inv("i1"), inv("i1", "B", "C")]))


def test_self_debt_rejected():
    with pytest.raises(ValidationError, match="debtor and creditor must differ"):
        PlanRequest.model_validate(request([inv(debtor="A", creditor="A")]))


@pytest.mark.parametrize("amount", [0, -100, 1.5, 100.0, "100", True, None])
def test_invalid_amount_rejected(amount):
    with pytest.raises(ValidationError):
        PlanRequest.model_validate(request([inv(amount=amount)]))


@pytest.mark.parametrize("debtor,creditor", [("Z", "B"), ("A", "Z")])
def test_unknown_party_rejected(debtor, creditor):
    with pytest.raises(ValidationError, match="unknown parties"):
        PlanRequest.model_validate(request([inv(debtor=debtor, creditor=creditor)]))


def test_duplicate_participant_rejected():
    with pytest.raises(ValidationError, match="duplicate participant ids"):
        PlanRequest.model_validate(request([inv()], participants=PARTICIPANTS + [{"id": "A", "name": "Again"}]))


def test_non_usd_rejected():
    with pytest.raises(ValidationError):
        PlanRequest.model_validate(request([inv()], currency="EUR"))


def test_extra_fields_rejected():
    with pytest.raises(ValidationError):
        PlanRequest.model_validate(request([{**inv(), "amount": 5}]))


def test_csv_valid():
    text = "invoice_id,debtor_id,creditor_id,amount_minor\ni1,A,B,10050\ni2,B,C,2500\n"
    assert parse_invoice_csv(text) == [inv("i1", "A", "B", 10050), inv("i2", "B", "C", 2500)]
    PlanRequest.model_validate(request(parse_invoice_csv(text)))


@pytest.mark.parametrize("amount", ["0", "-5", "100.50", "1e3", "abc", "", "1,000", "+5"])
def test_csv_invalid_amount_rejects_whole_file(amount):
    text = f"invoice_id,debtor_id,creditor_id,amount_minor\ni1,A,B,100\ni2,B,C,{amount}\n"
    with pytest.raises(InvoiceCSVError, match="line 3"):
        parse_invoice_csv(text)


def test_csv_wrong_header_rejected():
    with pytest.raises(InvoiceCSVError, match="header"):
        parse_invoice_csv("id,from,to,amount\ni1,A,B,100\n")


def test_csv_wrong_column_count_rejected():
    with pytest.raises(InvoiceCSVError, match="expected 4 columns"):
        parse_invoice_csv("invoice_id,debtor_id,creditor_id,amount_minor\ni1,A,B\n")


def test_csv_empty_rejected():
    with pytest.raises(InvoiceCSVError, match="no invoices"):
        parse_invoice_csv("invoice_id,debtor_id,creditor_id,amount_minor\n")
