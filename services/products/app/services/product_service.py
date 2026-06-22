from sqlalchemy.orm import Session

from services.products.app.models import InventoryReservation, Product
from services.products.app.schemas import InventoryReservationCreate, ProductCreate, ProductUpdate
from shared.exceptions.base import BadRequestError, ConflictError, NotFoundError


class ProductService:
    def __init__(self, db: Session):
        self.db = db

    def create(self, data: ProductCreate) -> Product:
        product = Product(**data.model_dump())
        self.db.add(product)
        self.db.commit()
        self.db.refresh(product)
        return product

    def get_by_id(self, product_id: str) -> Product:
        product = self.db.query(Product).filter(Product.id == product_id, Product.is_active).first()
        if not product:
            raise NotFoundError("Product not found")
        return product

    def get_all(self, skip: int = 0, limit: int = 100, category: str = None) -> list[Product]:
        query = self.db.query(Product).filter(Product.is_active)
        if category:
            query = query.filter(Product.category == category)
        return query.offset(skip).limit(limit).all()

    def update(self, product_id: str, data: ProductUpdate) -> Product:
        product = self.get_by_id(product_id)
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(product, key, value)
        self.db.commit()
        self.db.refresh(product)
        return product

    def delete(self, product_id: str) -> None:
        product = self.get_by_id(product_id)
        product.is_active = False
        self.db.commit()

    def reserve_inventory(self, data: InventoryReservationCreate) -> dict:
        existing = (
            self.db.query(InventoryReservation)
            .filter(InventoryReservation.saga_id == data.saga_id)
            .all()
        )
        if existing:
            return self._reservation_response(data.saga_id, existing)

        requested = self._aggregate_items(data.items)
        products = {
            product.id: product
            for product in self.db.query(Product)
            .filter(Product.id.in_(requested.keys()), Product.is_active)
            .all()
        }

        missing = sorted(set(requested) - set(products))
        if missing:
            raise NotFoundError(f"Products not found: {', '.join(missing)}")

        insufficient = [
            product_id
            for product_id, quantity in requested.items()
            if products[product_id].stock < quantity
        ]
        if insufficient:
            raise ConflictError(f"Insufficient stock for products: {', '.join(insufficient)}")

        reservations = []
        for product_id, quantity in requested.items():
            product = products[product_id]
            product.stock -= quantity
            reservation = InventoryReservation(
                saga_id=data.saga_id,
                product_id=product_id,
                quantity=quantity,
                status="reserved",
            )
            self.db.add(reservation)
            reservations.append(reservation)

        self.db.commit()
        return self._reservation_response(data.saga_id, reservations)

    def release_inventory(self, saga_id: str) -> dict:
        reservations = (
            self.db.query(InventoryReservation)
            .filter(InventoryReservation.saga_id == saga_id)
            .all()
        )
        if not reservations:
            raise NotFoundError("Inventory reservation not found")

        for reservation in reservations:
            if reservation.status == "released":
                continue
            product = self.db.query(Product).filter(Product.id == reservation.product_id).first()
            if not product:
                raise BadRequestError(f"Product {reservation.product_id} no longer exists")
            product.stock += reservation.quantity
            reservation.status = "released"

        self.db.commit()
        return self._reservation_response(saga_id, reservations)

    def _aggregate_items(self, items) -> dict[str, int]:
        requested: dict[str, int] = {}
        for item in items:
            requested[item.product_id] = requested.get(item.product_id, 0) + item.quantity
        return requested

    def _reservation_response(self, saga_id: str, reservations: list[InventoryReservation]) -> dict:
        statuses = {reservation.status for reservation in reservations}
        status = statuses.pop() if len(statuses) == 1 else "mixed"
        return {
            "saga_id": saga_id,
            "status": status,
            "reservations": [
                {
                    "product_id": reservation.product_id,
                    "quantity": reservation.quantity,
                    "status": reservation.status,
                }
                for reservation in reservations
            ],
        }
