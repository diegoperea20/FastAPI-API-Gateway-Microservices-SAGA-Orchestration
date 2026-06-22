from shared.config.base import Settings


class OrdersSettings(Settings):
    app_name: str = "Orders Service"
    debug: bool = True
    database_url: str = "sqlite:///./orders.db"
    secret_key: str = "orders-secret-key-change-in-production"
    products_service_url: str = "http://localhost:8002"
    users_service_url: str = "http://localhost:8001"


settings = OrdersSettings()
