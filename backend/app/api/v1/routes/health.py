"""Application health endpoints."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings, get_settings
from app.db.session import check_database_connection
from app.schemas.health import DatabaseHealthResponse, HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="Service health")
def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Report that the service is up.

    Deliberately dependency-free: no database or external service is touched
    yet, so a 200 means the process is serving requests.
    """
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.version,
        environment=settings.app_env,
    )


@router.get(
    "/health/db",
    response_model=DatabaseHealthResponse,
    summary="Database connectivity",
    responses={503: {"model": DatabaseHealthResponse}},
)
def database_health(
    response: Response,
) -> DatabaseHealthResponse:
    """Run a real ``SELECT 1`` against the configured database.

    Returns 503 when the database is unreachable, so a monitor cannot mistake
    an outage for a healthy service.
    """
    try:
        latency_ms = check_database_connection()
    except (SQLAlchemyError, OSError, TimeoutError) as exc:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return DatabaseHealthResponse(
            status="error",
            detail="Database unavailable.",
        )

    return DatabaseHealthResponse(
        status="ok",
        latency_ms=round(latency_ms, 2),
    )
