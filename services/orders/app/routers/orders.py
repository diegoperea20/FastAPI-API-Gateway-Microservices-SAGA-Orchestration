from typing import List

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session

from services.orders.app.database import get_db
from services.orders.app.schemas import OrderCreate, OrderResponse, OrderUpdate, SagaTransactionResponse
from services.orders.app.services.order_service import OrderService
from shared.exceptions.base import UnauthorizedError

router = APIRouter(tags=["Orders"])


def _get_user_id(x_user_id: str = Header(...)) -> str:
    if not x_user_id:
        raise UnauthorizedError("Missing user ID")
    return x_user_id


@router.post("/", response_model=OrderResponse, status_code=201)
def create_order(
    data: OrderCreate,
    user_id: str = Depends(_get_user_id),
    db: Session = Depends(get_db),
):
    return OrderService(db).create(user_id, data)


@router.get("/", response_model=List[OrderResponse])
def list_orders(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    user_id: str = Depends(_get_user_id),
    db: Session = Depends(get_db),
):
    return OrderService(db).get_by_user(user_id, skip, limit)


@router.get("/all", response_model=List[OrderResponse])
def list_all_orders(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    _: str = Depends(_get_user_id),
    db: Session = Depends(get_db),
):
    return OrderService(db).get_all(skip, limit)


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: str,
    user_id: str = Depends(_get_user_id),
    db: Session = Depends(get_db),
):
    order = OrderService(db).get_by_id(order_id)
    if order.user_id != user_id:
        raise UnauthorizedError("Not authorized to view this order")
    return order


@router.get("/{order_id}/saga", response_model=SagaTransactionResponse)
def get_order_saga(
    order_id: str,
    user_id: str = Depends(_get_user_id),
    db: Session = Depends(get_db),
):
    order = OrderService(db).get_by_id(order_id)
    if order.user_id != user_id:
        raise UnauthorizedError("Not authorized to view this order saga")
    return OrderService(db).get_saga_by_order(order_id)


@router.get("/sagas/{saga_id}", response_model=SagaTransactionResponse)
def get_saga(
    saga_id: str,
    _: str = Depends(_get_user_id),
    db: Session = Depends(get_db),
):
    return OrderService(db).get_saga(saga_id)


@router.put("/{order_id}", response_model=OrderResponse)
def update_order(
    order_id: str,
    data: OrderUpdate,
    db: Session = Depends(get_db),
):
    return OrderService(db).update(order_id, data)
