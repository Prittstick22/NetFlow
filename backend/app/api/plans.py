from fastapi import APIRouter, Depends, Header, HTTPException

from app.integrations.solana.adapter import SolanaAdapter
from app.models.invoices import PlanRequest
from app.models.settlement import ApproveRequest
from app.services.plans import PlanNotFound, create_plan, get_plan
from app.services.settlement import (
    AdapterFactory,
    PlanConflict,
    SettlementUnavailable,
    approve_plan,
    reconcile_plan,
    settle_plan,
)

router = APIRouter(prefix="/plans", tags=["plans"])


def adapter_factory() -> AdapterFactory:
    """Dev's devnet adapter, configured from server-side .env and wallet map."""
    return SolanaAdapter


def _http(exc: Exception) -> HTTPException:
    if isinstance(exc, PlanNotFound):
        return HTTPException(404, "plan not found")
    if isinstance(exc, PlanConflict):
        return HTTPException(409, str(exc))
    if isinstance(exc, SettlementUnavailable):
        return HTTPException(503, str(exc))
    return HTTPException(422, str(exc))


@router.post("", status_code=201)
def post_plan(request: PlanRequest) -> dict:
    try:
        return create_plan(request)
    except ValueError as exc:  # finance engine rejected the input
        raise _http(exc) from exc


@router.get("/{plan_id}")
def read_plan(plan_id: str) -> dict:
    try:
        return get_plan(plan_id)
    except PlanNotFound as exc:
        raise _http(exc) from exc


@router.post("/{plan_id}/approve")
def post_approve(plan_id: str, request: ApproveRequest) -> dict:
    try:
        return approve_plan(plan_id, request)
    except (PlanNotFound, PlanConflict, ValueError) as exc:
        raise _http(exc) from exc


@router.post("/{plan_id}/settle")
async def post_settle(
    plan_id: str,
    idempotency_key: str = Header(alias="Idempotency-Key", min_length=1, max_length=200),
    factory: AdapterFactory = Depends(adapter_factory),
) -> dict:
    try:
        return await settle_plan(plan_id, idempotency_key, factory)
    except (PlanNotFound, PlanConflict, SettlementUnavailable, ValueError) as exc:
        raise _http(exc) from exc


@router.post("/{plan_id}/reconcile")
async def post_reconcile(plan_id: str, factory: AdapterFactory = Depends(adapter_factory)) -> dict:
    """Check journaled signatures on devnet. Read-only: never signs or re-sends."""
    try:
        return await reconcile_plan(plan_id, factory)
    except (PlanNotFound, PlanConflict, SettlementUnavailable) as exc:
        raise _http(exc) from exc
