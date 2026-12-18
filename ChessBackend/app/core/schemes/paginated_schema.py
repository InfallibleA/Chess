from pydantic import BaseModel, Field


class PaginatedSchema[ResponseSchema](BaseModel):
    count: int
    offset: int
    page: int
    page_size: int
    data: list[ResponseSchema] | None = Field(default=None)
