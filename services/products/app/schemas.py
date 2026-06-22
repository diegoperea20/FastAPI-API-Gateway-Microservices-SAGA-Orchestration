from datetime import datetime
from typing import Optional

from pydantic import Field

from shared.schemas.base import BaseSchema


class ProductCreate(BaseSchema):
    name: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None
    price: float = Field(gt=0)
    stock: int = Field(ge=0, default=0)
    category: Optional[str] = Field(default=None, max_length=100)


class ProductUpdate(BaseSchema):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = None
    price: Optional[float] = Field(default=None, gt=0)
    stock: Optional[int] = Field(default=None, ge=0)
    category: Optional[str] = Field(default=None, max_length=100)
    is_active: Optional[bool] = None


class ProductResponse(BaseSchema):
    id: str
    name: str
    description: Optional[str] = None
    price: float
    stock: int
    category: Optional[str] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class InventoryReservationItem(BaseSchema):
    product_id: str
    quantity: int = Field(ge=1)


class InventoryReservationCreate(BaseSchema):
    saga_id: str = Field(min_length=1)
    items: list[InventoryReservationItem]


class InventoryReservationDetail(BaseSchema):
    product_id: str
    quantity: int
    status: str


class InventoryReservationResponse(BaseSchema):
    saga_id: str
    status: str
    reservations: list[InventoryReservationDetail]
