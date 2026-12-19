"""FastAPI application entry point.

Run locally from the ``backend/`` directory:

    .venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.v1.router import api_router
from app.api.v1.routes import health
from app.core.config import Settings, get_settings
from app.db.session import dispose_engine


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Release pooled database connections when the app shuts down."""
    yield
    dispose_engine()


async def _validation_error_handler(
    _: Request, exc: RequestValidationError
) -> JSONResponse:
    """Return validation details without echoing submitted values.

    FastAPI includes the rejected input by default, which can expose passwords
    or tokens in error responses and logs.
    """
    errors = [
        {key: value for key, value in error.items() if key != "input"}
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={"detail": jsonable_encoder(errors)},
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = settings or get_settings()

    application = FastAPI(
        title=settings.app_name,
        version=settings.version,
        debug=settings.debug,
        docs_url="/docs" if settings.is_development else None,
        redoc_url=None,
        lifespan=lifespan,
    )

    application.add_exception_handler(
        RequestValidationError, _validation_error_handler
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    class SecurityMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request: Request, call_next):
            if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
                origin = request.headers.get("origin")
                if origin is not None and origin not in settings.cors_origins:
                    return JSONResponse(
                        status_code=403,
                        content={"detail": "Origin not allowed."},
                    )
            response = await call_next(request)
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
            response.headers["Permissions-Policy"] = "geolocation=(), microphone=()"
            return response

    application.add_middleware(SecurityMiddleware)

    # Service health lives at the root so monitors and load balancers can reach
    # it without knowing the API version.
    application.include_router(health.router)

    # Versioned feature routes; empty until the first feature lands.
    application.include_router(api_router, prefix=settings.api_v1_prefix)

    return application


app = create_app()
