from uuid import uuid4

import httpx
from sqlalchemy.orm import Session

from services.orders.app.config import settings
from services.orders.app.models import Order, OrderItem, SagaTransaction
from services.orders.app.schemas import OrderCreate, OrderUpdate
from shared.exceptions.base import BadRequestError, ConflictError, NotFoundError


class OrderService:
    def __init__(self, db: Session):
        self.db = db

    def _validate_products(self, items: list[dict]) -> dict:
        with httpx.Client(base_url=settings.products_service_url, timeout=5.0) as client:
            product_cache = {}
            for item in items:
                product_id = item["product_id"]
                if product_id in product_cache:
                    continue
                resp = client.get(f"/{product_id}")
                if resp.status_code != 200:
                    raise NotFoundError(f"Product {product_id} not found")
                product_cache[product_id] = resp.json()

            total = 0.0
            order_items = []
            for item in items:
                product = product_cache[item["product_id"]]
                unit_price = product["price"]
                quantity = item["quantity"]
                subtotal = round(unit_price * quantity, 2)
                total += subtotal
                order_items.append({
                    "product_id": product["id"],
                    "product_name": product["name"],
                    "quantity": quantity,
                    "unit_price": unit_price,
                    "subtotal": subtotal,
                })
            return {"items": order_items, "total": round(total, 2)}

    def create(self, user_id: str, data: OrderCreate) -> Order:
        saga_id = str(uuid4())
        saga = SagaTransaction(saga_id=saga_id)
        self.db.add(saga)
        self.db.commit()

        items_data = [item.model_dump() for item in data.items]
        validation = self._validate_products(items_data)
        reservation_items = self._aggregate_items(items_data)
        self._reserve_inventory(user_id, saga_id, reservation_items)
        saga.status = "inventory_reserved"
        saga.completed_steps = "reserve_inventory"
        saga.current_step = "create_order"
        self.db.commit()

        try:
            order = Order(
                user_id=user_id,
                status="pending",
                total_amount=validation["total"],
                shipping_address=data.shipping_address,
            )
            self.db.add(order)
            self.db.flush()

            for item in validation["items"]:
                order_item = OrderItem(order_id=order.id, **item)
                self.db.add(order_item)

            saga.order_id = order.id
            saga.status = "completed"
            saga.completed_steps = "reserve_inventory,create_order"
            saga.current_step = "completed"
            self.db.commit()
            self.db.refresh(order)
            return order
        except Exception as exc:
            self.db.rollback()
            try:
                self._release_inventory(user_id, saga_id)
                saga = self._get_saga(saga_id)
                saga.status = "compensated"
                saga.current_step = "release_inventory"
                saga.compensation_error = None
                self.db.commit()
            except Exception as compensation_exc:
                self.db.rollback()
                saga = self._get_saga(saga_id)
                saga.status = "compensation_failed"
                saga.current_step = "release_inventory"
                saga.compensation_error = str(compensation_exc)
                self.db.commit()
                raise BadRequestError(
                    f"Order creation failed and inventory compensation failed for saga {saga_id}"
                ) from compensation_exc
            raise BadRequestError(f"Order creation failed; inventory reservation was released for saga {saga_id}") from exc

    def get_by_id(self, order_id: str) -> Order:
        order = self.db.query(Order).filter(Order.id == order_id).first()
        if not order:
            raise NotFoundError("Order not found")
        return order

    def get_by_user(self, user_id: str, skip: int = 0, limit: int = 100) -> list[Order]:
        return (
            self.db.query(Order)
            .filter(Order.user_id == user_id)
            .order_by(Order.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    def get_all(self, skip: int = 0, limit: int = 100) -> list[Order]:
        return self.db.query(Order).order_by(Order.created_at.desc()).offset(skip).limit(limit).all()

    def update(self, order_id: str, data: OrderUpdate) -> Order:
        order = self.get_by_id(order_id)
        previous_status = order.status
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(order, key, value)

        if update_data.get("status") == "cancelled" and previous_status != "cancelled":
            saga = self.db.query(SagaTransaction).filter(SagaTransaction.order_id == order.id).first()
            if saga and saga.status == "completed":
                self._release_inventory(order.user_id, saga.saga_id)
                saga.status = "compensated"
                saga.current_step = "release_inventory"
                saga.completed_steps = f"{saga.completed_steps},release_inventory"

        self.db.commit()
        self.db.refresh(order)
        return order

    def get_saga(self, saga_id: str) -> SagaTransaction:
        return self._get_saga(saga_id)

    def get_saga_by_order(self, order_id: str) -> SagaTransaction:
        saga = self.db.query(SagaTransaction).filter(SagaTransaction.order_id == order_id).first()
        if not saga:
            raise NotFoundError("Saga transaction not found for order")
        return saga

    def _get_saga(self, saga_id: str) -> SagaTransaction:
        saga = self.db.query(SagaTransaction).filter(SagaTransaction.saga_id == saga_id).first()
        if not saga:
            raise NotFoundError("Saga transaction not found")
        return saga

    def _aggregate_items(self, items: list[dict]) -> list[dict]:
        requested: dict[str, int] = {}
        for item in items:
            product_id = item["product_id"]
            requested[product_id] = requested.get(product_id, 0) + item["quantity"]
        return [
            {"product_id": product_id, "quantity": quantity}
            for product_id, quantity in requested.items()
        ]

    def _reserve_inventory(self, user_id: str, saga_id: str, items: list[dict]) -> None:
        self._call_inventory(
            "post",
            "/inventory/reservations",
            user_id,
            json={"saga_id": saga_id, "items": items},
        )

    def _release_inventory(self, user_id: str, saga_id: str) -> None:
        self._call_inventory(
            "post",
            f"/inventory/reservations/{saga_id}/release",
            user_id,
        )

    def _call_inventory(self, method: str, path: str, user_id: str, **kwargs) -> dict:
        try:
            with httpx.Client(base_url=settings.products_service_url, timeout=5.0) as client:
                response = client.request(method, path, headers={"X-User-Id": user_id}, **kwargs)
        except httpx.HTTPError as exc:
            raise BadRequestError(f"Products service unavailable: {exc}") from exc

        if response.status_code in (200, 201):
            return response.json()

        detail = self._error_detail(response)
        if response.status_code == 404:
            raise NotFoundError(detail)
        if response.status_code == 409:
            raise ConflictError(detail)
        raise BadRequestError(detail)

    def _error_detail(self, response: httpx.Response) -> str:
        try:
            body = response.json()
        except ValueError:
            return response.text or "Products service request failed"
        return str(body.get("detail", body))
