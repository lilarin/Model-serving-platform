from uuid import UUID

from pydantic import BaseModel, Field


class Page[T](BaseModel):
    items: list[T]
    page: int = Field(gt=0)
    limit: int = Field(gt=0)
    total: int = Field(ge=0)


class TenantAccountView(BaseModel):
    tenant_id: UUID
    email: str
