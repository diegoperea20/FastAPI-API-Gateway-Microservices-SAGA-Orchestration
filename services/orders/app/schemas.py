from datetime import datetime
from typing import List, Optional

from pydantic import Field

from shared.schemas.base import BaseSchema


class OrderItemCreate(BaseSchema):
    product_id: str
    quantity: int = Field(ge=1)


class OrderCreate(BaseSchema):
    items: List[OrderItemCreate] = Field(min_length=1)
    shipping_address: Optional[str] = None


class OrderItemResponse(BaseSchema):
    id: str
    product_id: str
    product_name: str
    quantity: int
    unit_price: float
    subtotal: float


class OrderResponse(BaseSchema):
    id: str
    user_id: str
    status: str
    total_amount: float
    shipping_address: Optional[str] = None
    items: List[OrderItemResponse]
    created_at: datetime
    updated_at: datetime


class OrderUpdate(BaseSchema):
    status: Optional[str] = Field(default=None, pattern="^(pending|confirmed|shipped|delivered|cancelled)$")
    shipping_address: Optional[str] = None


class SagaTransactionResponse(BaseSchema):
    saga_id: str
    order_id: Optional[str] = None
    status: str
    current_step: str
    completed_steps: str
    compensation_error: Optional[str] = None
    created_at: datetime
    updated_at: datetime
