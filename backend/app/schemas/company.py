"""Company (tenant) request and response schemas."""

from pydantic import Field

from app.schemas.common import Name, ORMModel, Slug, TimestampedRead


class CompanyCreate(ORMModel):
    """Payload to create a company."""

    name: Name = Field(description="Display name.")
    slug: Slug = Field(description="Unique lowercase URL identifier.")
    is_active: bool = Field(default=True, description="Whether the tenant is active.")


class CompanyUpdate(ORMModel):
    """Payload to change a company. Omitted fields stay unchanged."""

    name: Name | None = None
    slug: Slug | None = None
    is_active: bool | None = None


class CompanyRead(TimestampedRead):
    """A stored company."""

    name: str
    slug: str
    is_active: bool
