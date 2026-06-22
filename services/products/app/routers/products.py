from typing import List, Optional

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session

from services.products.app.database import get_db
from services.products.app.schemas import (
    InventoryReservationCreate,
    InventoryReservationResponse,
    ProductCreate,
    ProductResponse,
    ProductUpdate,
)
from services.products.app.services.product_service import ProductService
from shared.exceptions.base import UnauthorizedError
from shared.schemas.base import MessageResponse

router = APIRouter(tags=["Products"])


def _get_user_id(x_user_id: str = Header(...)) -> str:
    if not x_user_id:
        raise UnauthorizedError("Missing user ID")
    return x_user_id


@router.post("/", response_model=ProductResponse, status_code=201)
def create_product(
    data: ProductCreate,
    user_id: str = Depends(_get_user_id),
    db: Session = Depends(get_db),
):
    return ProductService(db).create(data)


@router.get("/", response_model=List[ProductResponse])
def list_products(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    category: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    return ProductService(db).get_all(skip, limit, category)


@router.get("/{product_id}", response_model=ProductResponse)
def get_product(product_id: str, db: Session = Depends(get_db)):
    return ProductService(db).get_by_id(product_id)


@router.put("/{product_id}", response_model=ProductResponse)
def update_product(product_id: str, data: ProductUpdate, db: Session = Depends(get_db)):
    return ProductService(db).update(product_id, data)


@router.delete("/{product_id}", response_model=MessageResponse)
def delete_product(product_id: str, db: Session = Depends(get_db)):
    ProductService(db).delete(product_id)
    return MessageResponse(message="Product deleted successfully")


@router.post("/inventory/reservations", response_model=InventoryReservationResponse, status_code=201)
def reserve_inventory(
    data: InventoryReservationCreate,
    _: str = Depends(_get_user_id),
    db: Session = Depends(get_db),
):
    return ProductService(db).reserve_inventory(data)


@router.post("/inventory/reservations/{saga_id}/release", response_model=InventoryReservationResponse)
def release_inventory(
    saga_id: str,
    _: str = Depends(_get_user_id),
    db: Session = Depends(get_db),
):
    return ProductService(db).release_inventory(saga_id)
