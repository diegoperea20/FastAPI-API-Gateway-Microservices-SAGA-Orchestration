from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict


class BaseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class MessageResponse(BaseSchema):
    message: str
    status_code: int = 200


class PaginatedResponse(BaseSchema):
    items: list
    total: int
    page: int
    page_size: int


class HealthResponse(BaseSchema):
    service: str
    status: str = "healthy"
    timestamp: datetime = datetime.now(timezone.utc)
