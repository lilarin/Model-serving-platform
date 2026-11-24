from pydantic import BaseModel, ConfigDict, Field


class Page[T](BaseModel):
    model_config = ConfigDict(from_attributes=True)
    items: list[T]
    page: int = Field(gt=0)
    limit: int = Field(gt=0)
    total: int = Field(ge=0)
