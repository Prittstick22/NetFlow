from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, StrictInt, StrictStr
from app.api.plans import router as plans_router
from app.database import connection, initialise
from app.finance import Invoice, calculate_netting

@asynccontextmanager
async def lifespan(app: FastAPI):
    initialise()
    yield

app = FastAPI(title="NetFlow", lifespan=lifespan)
app.include_router(plans_router)


class ParticipantInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: StrictStr
    name: StrictStr


class InvoiceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    invoice_id: StrictStr
    debtor_id: StrictStr
    creditor_id: StrictStr
    amount_minor: StrictInt


class PreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    participants: list[ParticipantInput]
    invoices: list[InvoiceInput]
    currency: Literal["USD"]

@app.get("/health")
def health():
    with connection() as db:
        db.execute("SELECT 1").fetchone()
    return {"status": "ok"}


@app.post("/plans/preview")
def preview_plan(request: PreviewRequest):
    participant_ids = [participant.id for participant in request.participants]
    if len(participant_ids) != len(set(participant_ids)):
        raise HTTPException(status_code=422, detail="participant IDs must be unique")
    participant_set = set(participant_ids)
    if any(
        invoice.debtor_id not in participant_set or invoice.creditor_id not in participant_set
        for invoice in request.invoices
    ):
        raise HTTPException(status_code=422, detail="invoice participants must be declared")

    try:
        result = calculate_netting(
            [Invoice(**invoice.model_dump()) for invoice in request.invoices],
            participant_ids=participant_ids,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {
        "currency": request.currency,
        "balances": result.balances,
        "transfers": [
            {
                "debtor_id": transfer.debtor_id,
                "creditor_id": transfer.creditor_id,
                "amount_minor": transfer.amount_minor,
                "status": "pending",
            }
            for transfer in result.transfers
        ],
        "metrics": {
            "gross_minor": result.metrics.gross_minor,
            "net_minor": result.metrics.net_minor,
            "avoided_minor": result.metrics.avoided_minor,
            "reduction_pct": result.metrics.reduction_pct,
            "gross_count": result.metrics.gross_count,
            "net_count": result.metrics.net_count,
        },
    }
