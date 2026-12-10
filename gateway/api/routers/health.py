from fastapi import APIRouter

from gateway import errors
from gateway.api.models import HealthResponse

router = APIRouter(tags=["service"])


@router.get("/health", responses=errors.error_responses())
async def get_health() -> HealthResponse:
    # The process answers; httpbin being down is reported by the routes that need it, as 502/504
    return HealthResponse()
