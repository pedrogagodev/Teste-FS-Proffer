import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.presentation.dependencies import DBSession
from app.presentation.schemas.health import HealthResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health check",
    responses={503: {"model": HealthResponse, "description": "Service degraded"}},
)
async def health_check(session: DBSession) -> JSONResponse:
    try:
        _ = await session.execute(text("SELECT 1"))
        return JSONResponse(
            status_code=200,
            content=HealthResponse(status="ok", database="connected").model_dump(),
        )
    except Exception as exc:
        logger.error("Health check failed: %s", exc)
        return JSONResponse(
            status_code=503,
            content=HealthResponse(
                status="degraded", database=f"error: {exc}"
            ).model_dump(),
        )

