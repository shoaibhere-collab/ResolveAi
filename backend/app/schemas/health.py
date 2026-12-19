"""Schemas for service health reporting."""

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Payload returned by ``GET /health``."""

    status: Literal["ok"] = Field(default="ok", description="Service status.")
    service: str = Field(description="Human-readable service name.")
    version: str = Field(description="Running application version.")
    environment: str = Field(description="Deployment environment name.")


class DatabaseHealthResponse(BaseModel):
    """Payload returned by ``GET /health/db``."""

    status: Literal["ok", "error"] = Field(description="Database status.")
    latency_ms: float | None = Field(
        default=None, description="Connectivity round-trip in milliseconds."
    )
    detail: str | None = Field(
        default=None, description="Error summary when the check fails."
    )
