from fastapi import APIRouter, HTTPException

from app.models.invoices import PlanRequest
from app.services.plans import PlanNotFound, create_plan, get_plan

router = APIRouter(prefix="/plans", tags=["plans"])


@router.post("", status_code=201)
def post_plan(request: PlanRequest) -> dict:
    try:
        return create_plan(request)
    except ValueError as exc:  # finance engine rejected the input
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/{plan_id}")
def read_plan(plan_id: str) -> dict:
    try:
        return get_plan(plan_id)
    except PlanNotFound:
        raise HTTPException(status_code=404, detail="plan not found")
