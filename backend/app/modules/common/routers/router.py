from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from ...core.schemas import (
    FinancialStrategistRequest,
    FinancialStrategistResponse,
    FormulaCalculationRequest,
    FormulaCalculationResponse,
    RagQueryRequest,
    RagQueryResponse,
)
from ..services import CFOBuddyService

router = APIRouter(prefix="/cfobuddy", tags=["CFOBuddy"])
service = CFOBuddyService()


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "module": "CFOBuddy"}


@router.post("/rag/query")
async def rag_query(payload: RagQueryRequest):
    return StreamingResponse(service.rag_answer(payload.query), media_type="application/x-ndjson")


@router.post(
    "/financial-strategist/evaluate",
    response_model=FinancialStrategistResponse,
)
async def evaluate_financials(
    payload: FinancialStrategistRequest,
) -> FinancialStrategistResponse:
    return service.evaluate_financials(payload)


@router.post(
    "/formula/calculate",
    response_model=FormulaCalculationResponse,
)
async def calculate_formula(
    payload: FormulaCalculationRequest,
) -> FormulaCalculationResponse:
    return service.calculate_formula(payload)
